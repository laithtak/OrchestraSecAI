"""Durable evidence extraction using private storage and a leased processing row."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from anyio import to_thread
from sqlalchemy import and_, or_, select, update

from orchestrasecai.domain.evidence.parser import RejectedDocument, kind_for_filename
from orchestrasecai.domain.evidence.storage import artifact_store, malware_scan, parse_document
from orchestrasecai.persistence.session import async_session_factory
from orchestrasecai.persistence.tables.grc_artifact import GrcArtifact, GrcArtifactChunk

MAX_ATTEMPTS = 3
LEASE_DURATION = timedelta(minutes=3)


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
