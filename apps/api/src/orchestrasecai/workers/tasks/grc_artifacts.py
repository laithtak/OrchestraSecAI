"""Durable evidence extraction using private storage and a leased processing row."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from anyio import to_thread
from sqlalchemy import and_, delete, or_, select, update

from orchestrasecai.api.services.audit import log_audit
from orchestrasecai.domain.evidence.parser import RejectedDocument, kind_for_filename
from orchestrasecai.domain.evidence.storage import artifact_store, malware_scan, parse_document
from orchestrasecai.persistence.session import async_session_factory
from orchestrasecai.persistence.tables.grc import GrcEvidenceRevision
from orchestrasecai.persistence.tables.grc_artifact import (
    GrcArtifact,
    GrcArtifactChunk,
    GrcArtifactUploadIntent,
)

MAX_ATTEMPTS = 3
LEASE_DURATION = timedelta(minutes=3)
ORPHAN_GRACE = timedelta(minutes=10)


def _extract(artifact: GrcArtifact) -> list[dict]:
    data = artifact_store().read(artifact.storage_key, artifact.size_bytes)
    if sha256(data).hexdigest() != artifact.sha256:
        raise RejectedDocument("Artifact integrity check failed")
    malware_scan(data)
    return parse_document(data, kind_for_filename(artifact.filename))


async def process_grc_artifact_task(_ctx) -> bool:
    now = datetime.now(UTC)
    lease = uuid4()
    recovered = and_(GrcArtifact.status == "processing", GrcArtifact.lease_until <= now)
    async with async_session_factory.begin() as db:
        await db.execute(
            update(GrcArtifact)
            .where(recovered, GrcArtifact.attempts >= MAX_ATTEMPTS)
            .values(status="failed", lease_token=None, lease_until=None)
        )
        artifact = await db.scalar(
            select(GrcArtifact)
            .where(
                or_(GrcArtifact.status == "quarantined", recovered),
                GrcArtifact.attempts < MAX_ATTEMPTS,
                GrcArtifact.purge_lease_token.is_(None),
            )
            .order_by(GrcArtifact.created_at, GrcArtifact.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if artifact is None:
            return False
        artifact.status = "processing"
        artifact.attempts += 1
        artifact.lease_token = lease
        artifact.lease_until = now + LEASE_DURATION

    chunks = []
    try:
        chunks = await to_thread.run_sync(_extract, artifact)
        status = "ready"
    except RejectedDocument:
        status = "rejected"
    except Exception:  # noqa: BLE001 - record a bounded retry without exposing operational secrets
        status = "failed" if artifact.attempts >= MAX_ATTEMPTS else "quarantined"

    async with async_session_factory.begin() as db:
        claimed = await db.scalar(
            select(GrcArtifact.id)
            .where(GrcArtifact.id == artifact.id, GrcArtifact.lease_token == lease)
            .with_for_update()
        )
        if claimed is None:
            return False
        db.add_all(
            [
                GrcArtifactChunk(
                    artifact_id=artifact.id,
                    org_id=artifact.org_id,
                    assessment_id=artifact.assessment_id,
                    ordinal=ordinal,
                    page=record["page"],
                    section=record["section"],
                    content=record["text"],
                    language=record["language"],
                    language_confidence=record["language_confidence"],
                    table_cells=record["table_cells"],
                )
                for ordinal, record in enumerate(chunks)
            ]
        )
        await db.execute(
            update(GrcArtifact)
            .where(GrcArtifact.id == artifact.id, GrcArtifact.lease_token == lease)
            .values(status=status, lease_token=None, lease_until=None)
        )
    if status == "ready" and _ctx.get("redis") is not None:
        await _ctx["redis"].enqueue_job("embed_grc_artifact_task", str(artifact.id))
    return True


async def reconcile_grc_upload_intent_task(_ctx) -> bool:
    """Remove an object left by a failed or ambiguous artifact DB commit."""
    now = datetime.now(UTC)
    lease = uuid4()
    async with async_session_factory.begin() as db:
        intent = await db.scalar(
            select(GrcArtifactUploadIntent)
            .where(
                GrcArtifactUploadIntent.created_at <= now - ORPHAN_GRACE,
                or_(
                    GrcArtifactUploadIntent.lease_until.is_(None),
                    GrcArtifactUploadIntent.lease_until <= now,
                ),
            )
            .order_by(GrcArtifactUploadIntent.created_at, GrcArtifactUploadIntent.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if intent is None:
            return False
        intent.lease_token = lease
        intent.lease_until = now + LEASE_DURATION

    try:
        await to_thread.run_sync(artifact_store().delete, intent.storage_key)
    except Exception:  # noqa: BLE001 - retry after lease expiry without exposing storage details
        return False

    async with async_session_factory.begin() as db:
        claimed = await db.scalar(
            select(GrcArtifactUploadIntent)
            .where(
                GrcArtifactUploadIntent.id == intent.id,
                GrcArtifactUploadIntent.lease_token == lease,
            )
            .with_for_update()
        )
        if claimed is None:
            return False
        await log_audit(
            db,
            claimed.org_id,
            None,
            "grc.artifact.orphan_reconciled",
            "grc_artifact",
            str(claimed.id),
        )
        await db.delete(claimed)
    return True


async def purge_grc_artifact_task(_ctx) -> bool:
    """Remove expired bytes and text, preserving immutable provenance and reviews."""
    now = datetime.now(UTC)
    lease = uuid4()
    async with async_session_factory.begin() as db:
        artifact = await db.scalar(
            select(GrcArtifact)
            .join(GrcEvidenceRevision, GrcEvidenceRevision.id == GrcArtifact.evidence_revision_id)
            .where(
                GrcArtifact.purge_after <= now,
                GrcEvidenceRevision.expires_at <= now,
                GrcArtifact.purged_at.is_(None),
                or_(
                    GrcArtifact.purge_lease_until.is_(None),
                    GrcArtifact.purge_lease_until <= now,
                ),
                GrcArtifact.status != "processing",
            )
            .order_by(GrcArtifact.purge_after, GrcArtifact.id)
            .with_for_update(of=GrcArtifact, skip_locked=True)
            .limit(1)
        )
        if artifact is None:
            return False
        artifact.status = "purging"
        artifact.purge_lease_token = lease
        artifact.purge_lease_until = now + LEASE_DURATION

    try:
        await to_thread.run_sync(artifact_store().delete, artifact.storage_key)
    except Exception:  # noqa: BLE001 - retry after lease expiry without exposing storage details
        return False

    async with async_session_factory.begin() as db:
        claimed = await db.scalar(
            select(GrcArtifact)
            .where(GrcArtifact.id == artifact.id, GrcArtifact.purge_lease_token == lease)
            .with_for_update()
        )
        if claimed is None:
            return False
        await db.execute(
            delete(GrcArtifactChunk).where(
                GrcArtifactChunk.org_id == claimed.org_id,
                GrcArtifactChunk.assessment_id == claimed.assessment_id,
                GrcArtifactChunk.artifact_id == claimed.id,
            )
        )
        claimed.status = "purged"
        claimed.purged_at = datetime.now(UTC)
        claimed.purge_lease_token = None
        claimed.purge_lease_until = None
        await log_audit(
            db,
            claimed.org_id,
            None,
            "grc.artifact.retention_purge",
            "grc_artifact",
            str(claimed.id),
        )
    return True


async def embed_grc_artifact_task(ctx, artifact_id: str) -> bool:
    """Embed one current chunk, then queue the next; ARQ retries failed calls."""
    from uuid import UUID

    from redis.asyncio import Redis
    from sqlalchemy import exists

    from orchestrasecai.ai.grc_gateway.budget import RedisBudget
    from orchestrasecai.ai.grc_gateway.embeddings import embed_private_text
    from orchestrasecai.ai.grc_gateway.policy import load_deployment_policy
    from orchestrasecai.ai.grc_gateway.tenant import load_tenant_policy
    from orchestrasecai.api.services.grc import database_now, latest_evidence
    from orchestrasecai.api.services.grc_artifacts import persist_chunk_embeddings
    from orchestrasecai.config import get_settings
    from orchestrasecai.persistence.tables.grc import GrcAssessment
    from orchestrasecai.persistence.tables.grc_artifact import GrcArtifactEmbedding

    artifact_uuid = UUID(artifact_id)
    async with async_session_factory() as db:
        artifact = await db.get(GrcArtifact, artifact_uuid)
        if artifact is None or artifact.status != "ready":
            return False
        assessment = await db.get(GrcAssessment, artifact.assessment_id)
        if assessment is None or assessment.org_id != artifact.org_id:
            return False
        now = await database_now(db)
        current = (
            latest_evidence(assessment)
            .with_only_columns(GrcEvidenceRevision.id)
            .where(GrcEvidenceRevision.expires_at > now)
        )
        if artifact.evidence_revision_id not in set(await db.scalars(current)):
            return False
        deployment = load_deployment_policy()
        tenant = await load_tenant_policy(artifact.org_id) or deployment.default_policy()
        deployment.validate_tenant_policy(artifact.org_id, tenant)
        route = tenant.routes.get("artifact_embedding")
        if route is None or route.fallback is not None:
            return False
        provider = deployment.providers(artifact.org_id)[route.primary]
        model_id = f"{provider.id}@{provider.model}"
        if len(model_id) > 80:
            return False
        chunk = await db.scalar(
            select(GrcArtifactChunk)
            .where(
                GrcArtifactChunk.artifact_id == artifact_uuid,
                ~exists().where(
                    GrcArtifactEmbedding.artifact_id == GrcArtifactChunk.artifact_id,
                    GrcArtifactEmbedding.ordinal == GrcArtifactChunk.ordinal,
                    GrcArtifactEmbedding.model_id == model_id,
                ),
            )
            .order_by(GrcArtifactChunk.ordinal)
            .limit(1)
        )
        if chunk is None:
            return False
        ordinal, content = chunk.ordinal, chunk.content

    redis = Redis.from_url(get_settings().redis_url)
    try:
        model_id, vector = await embed_private_text(
            org_id=artifact.org_id,
            text=content,
            deployment=deployment,
            tenant=tenant,
            budget=RedisBudget(redis),
        )
        async with async_session_factory.begin() as db:
            assessment = await db.get(GrcAssessment, artifact.assessment_id)
            if assessment is None:
                return False
            await persist_chunk_embeddings(
                db, assessment, artifact_uuid, model_id, [(ordinal, vector)]
            )
        if ctx.get("redis") is not None:
            await ctx["redis"].enqueue_job("embed_grc_artifact_task", artifact_id)
        return True
    finally:
        await redis.aclose()
