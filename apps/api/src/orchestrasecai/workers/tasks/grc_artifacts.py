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
            db, claimed.org_id, None, "grc.artifact.orphan_reconciled", "grc_artifact", str(claimed.id)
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
        await db.execute(delete(GrcArtifactChunk).where(
            GrcArtifactChunk.org_id == claimed.org_id,
            GrcArtifactChunk.assessment_id == claimed.assessment_id,
            GrcArtifactChunk.artifact_id == claimed.id,
        ))
        claimed.status = "purged"
        claimed.purged_at = datetime.now(UTC)
        claimed.purge_lease_token = None
        claimed.purge_lease_until = None
        await log_audit(
            db, claimed.org_id, None, "grc.artifact.retention_purge", "grc_artifact", str(claimed.id)
        )
    return True
