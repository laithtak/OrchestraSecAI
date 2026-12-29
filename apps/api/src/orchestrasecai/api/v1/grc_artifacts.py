"""Authorized evidence upload, quarantine status, download, and retrieval."""

import asyncio
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from tempfile import SpooledTemporaryFile
from typing import Annotated, BinaryIO, Literal
from urllib.parse import quote
from uuid import UUID, uuid4

from anyio import to_thread
from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import select
from starlette.requests import ClientDisconnect

from orchestrasecai.api.deps import get_current_user
from orchestrasecai.api.grc_schemas import EvidenceRevisionIn, Page, Record
from orchestrasecai.api.services.audit import log_audit
from orchestrasecai.api.services.grc import (
    add_evidence_revision,
    database_now,
    latest_evidence,
    load_assessment,
)
from orchestrasecai.api.services.grc_artifacts import artifact_scope, search_artifacts
from orchestrasecai.api.v1.grc import (
    DB,
    AssessmentReader,
    EvidenceWriter,
    Paging,
    find_evidence,
)
from orchestrasecai.config import get_settings
from orchestrasecai.domain.evidence.parser import (
    MEDIA_TYPES,
    RejectedDocument,
    kind_for_filename,
    verify_signature,
)
from orchestrasecai.domain.evidence.storage import artifact_store
from orchestrasecai.persistence.tables.core import UserRole
from orchestrasecai.persistence.tables.grc import GrcAssessment, GrcEvidenceRevision
from orchestrasecai.persistence.tables.grc_artifact import (
    GrcArtifact,
    GrcArtifactChunk,
    GrcArtifactUploadIntent,
)
from orchestrasecai.security.grc_permissions import ASSESSMENTS_READ, EVIDENCE_WRITE
from orchestrasecai.security.rbac import require_permission

router = APIRouter(prefix="/grc/assessments/{assessment_id}", tags=["grc artifacts"])
Classification = Literal["internal", "confidential", "restricted"]
ArtifactStatus = Literal[
    "quarantined", "processing", "ready", "rejected", "failed", "purging", "purged"
]
_transfer_slots = asyncio.Semaphore(4)
PREVIEW_LENGTH = 16_000


class ArtifactOut(Record):
    id: UUID
    evidence_id: UUID
    evidence_revision_id: UUID
    filename: str
    media_type: str
    size_bytes: int
    sha256: str
    classification: Classification
    status: ArtifactStatus
    attempts: int
    created_at: datetime
    purge_after: datetime
    purged_at: datetime | None


class PreviewOut(Record):
    text: str
    truncated: bool


class SearchResult(Record):
    artifact_id: UUID
    evidence_revision_id: UUID
    sha256: str
    ordinal: int
    page: int | None
    section: str | None
    text: str
    language: Literal["en", "ar", "unknown"]
    language_confidence: float
    table_cells: list[str] | None


async def _receive(request: Request, stream: BinaryIO, kind: str) -> tuple[int, str]:
    budget = get_settings().grc_artifact_max_bytes
    digest = sha256()
    size = 0
    try:
        async with asyncio.timeout(30):
            async for part in request.stream():
                size += len(part)
                if size > budget:
                    raise HTTPException(413, "Evidence artifact exceeds the configured size limit")
                digest.update(part)
                await to_thread.run_sync(stream.write, part)
    except (ClientDisconnect, TimeoutError):
        raise HTTPException(408, "Incomplete evidence upload") from None
    if not size:
        raise HTTPException(422, "Evidence file is empty")
    stream.seek(0)
    try:
        verify_signature(kind, stream.read(4096))
    except RejectedDocument as exc:
        raise HTTPException(415, str(exc)) from None
    stream.seek(0)
    return size, digest.hexdigest()


def _store(key: str, stream: BinaryIO, length: int) -> None:
    artifact_store().put(key, stream, length)


@router.post("/evidence/{evidence_id}/artifacts", status_code=201)
async def upload_artifact(
    assessment_id: UUID,
    evidence_id: UUID,
    filename: Annotated[str, Query(min_length=1, max_length=180)],
    request: Request,
    db: DB,
    user: EvidenceWriter,
    classification: Classification = "confidential",
) -> ArtifactOut:
    try:
        kind = kind_for_filename(filename)
    except RejectedDocument as exc:
        raise HTTPException(415, str(exc)) from None
    context = await load_assessment(db, user.org_id, assessment_id)
    await find_evidence(db, context.assessment, evidence_id)
    await db.rollback()  # An incomplete client body must not hold a tenant DB connection.
    settings = get_settings()
    if not settings.grc_artifact_bucket or not settings.grc_artifact_clamd_socket:
        raise HTTPException(503, "Evidence storage and malware scanning must be configured")
    if _transfer_slots.locked():
        raise HTTPException(503, "Evidence transfer capacity reached")
    artifact_id = uuid4()
    key = f"grc/{user.org_id}/{assessment_id}/{artifact_id}/payload"
    async with _transfer_slots:
        with SpooledTemporaryFile(max_size=1024 * 1024) as stream:
            size, checksum = await _receive(request, stream, kind)
            # Persist a cleanup intent before object PUT. A failed or ambiguous
            # artifact commit leaves this row for the janitor to reconcile.
            actor = await get_current_user(request, db)
            require_permission(UserRole(actor.role), EVIDENCE_WRITE)
            if actor.org_id != user.org_id:
                raise HTTPException(404, "Assessment not found")
            context = await load_assessment(db, actor.org_id, assessment_id)
            await find_evidence(db, context.assessment, evidence_id)
            db.add(
                GrcArtifactUploadIntent(
                    id=artifact_id, org_id=actor.org_id, assessment_id=assessment_id
                )
            )
            await db.commit()
            try:
                await to_thread.run_sync(_store, key, stream, size)
            except Exception:  # noqa: BLE001 - store diagnostics can contain private endpoint data
                raise HTTPException(503, "Evidence storage unavailable") from None

    actor = await get_current_user(request, db)
    require_permission(UserRole(actor.role), EVIDENCE_WRITE)
    if actor.org_id != user.org_id:
        raise HTTPException(404, "Assessment not found")
    intent = await db.scalar(
        select(GrcArtifactUploadIntent)
        .where(
            GrcArtifactUploadIntent.id == artifact_id,
            GrcArtifactUploadIntent.org_id == actor.org_id,
            GrcArtifactUploadIntent.assessment_id == assessment_id,
            GrcArtifactUploadIntent.lease_token.is_(None),
        )
        .with_for_update()
    )
    if intent is None:
        raise HTTPException(503, "Evidence upload reconciliation is in progress")
    context = await load_assessment(db, actor.org_id, assessment_id, write=True)
    evidence = await find_evidence(db, context.assessment, evidence_id)
    latest = await db.scalar(
        latest_evidence(context.assessment).where(GrcEvidenceRevision.evidence_id == evidence_id)
    )
    revision = await add_evidence_revision(
        db,
        evidence,
        (latest.revision if latest else 0) + 1,
        actor.id,
        EvidenceRevisionIn(source=f"artifact:{artifact_id}", description="Uploaded evidence file"),
    )
    artifact = GrcArtifact(
        id=artifact_id,
        org_id=actor.org_id,
        assessment_id=assessment_id,
        evidence_id=evidence_id,
        evidence_revision_id=revision.id,
        filename=filename,
        media_type=MEDIA_TYPES[kind],
        size_bytes=size,
        sha256=checksum,
        classification=classification,
        status="quarantined",
        attempts=0,
        purge_after=max(
            revision.expires_at,
            datetime.now(UTC) + timedelta(days=settings.grc_artifact_retention_days),
        ),
    )
    db.add(artifact)
    await db.delete(intent)
    await db.flush()
    out = ArtifactOut.model_validate(artifact)
    await log_audit(
        db, actor.org_id, actor.id, "grc.artifact.upload", "grc_artifact", str(artifact.id)
    )
    await db.commit()
    return out


@router.get("/evidence/{evidence_id}/artifacts")
async def list_artifacts(
    assessment_id: UUID, evidence_id: UUID, db: DB, user: AssessmentReader, page: Paging
) -> Page[ArtifactOut]:
    context = await load_assessment(db, user.org_id, assessment_id)
    await find_evidence(db, context.assessment, evidence_id)
    rows, count = await page.query(
        db,
        select(GrcArtifact)
        .where(*artifact_scope(user.org_id, assessment_id), GrcArtifact.evidence_id == evidence_id)
        .order_by(GrcArtifact.created_at.desc(), GrcArtifact.id),
    )
    return page.out([ArtifactOut.model_validate(row) for row in rows.scalars()], count)


async def _ready_artifact(
    db: DB, org_id: UUID, assessment_id: UUID, artifact_id: UUID
) -> GrcArtifact:
    artifact = await db.scalar(
        select(GrcArtifact).where(
            *artifact_scope(org_id, assessment_id), GrcArtifact.id == artifact_id
        )
    )
    if artifact is None:
        raise HTTPException(404, "Artifact not found")
    if artifact.status != "ready":
        raise HTTPException(409, "Artifact is unavailable")
    current = (
        latest_evidence(GrcAssessment(id=assessment_id, org_id=org_id))
        .with_only_columns(GrcEvidenceRevision.id)
        .where(GrcEvidenceRevision.expires_at > await database_now(db))
    )
    if artifact.evidence_revision_id not in set(await db.scalars(current)):
        raise HTTPException(409, "Artifact evidence has expired or been superseded")
    return artifact


@router.get("/artifacts/{artifact_id}/preview")
async def artifact_preview(
    assessment_id: UUID, artifact_id: UUID, db: DB, user: AssessmentReader, response: Response
) -> PreviewOut:
    await _ready_artifact(db, user.org_id, assessment_id, artifact_id)
    chunk = GrcArtifactChunk
    text_rows = list(
        await db.scalars(
            select(chunk.content)
            .where(
                chunk.org_id == user.org_id,
                chunk.assessment_id == assessment_id,
                chunk.artifact_id == artifact_id,
            )
            .order_by(chunk.ordinal)
            .limit(21)
        )
    )
    text = "\n\n".join(text_rows)
    await log_audit(
        db, user.org_id, user.id, "grc.artifact.preview", "grc_artifact", str(artifact_id)
    )
    await db.commit()
    response.headers["Cache-Control"] = "no-store"
    return PreviewOut(
        text=text[:PREVIEW_LENGTH], truncated=len(text_rows) == 21 or len(text) > PREVIEW_LENGTH
    )


def _read(key: str, size: int, expected_hash: str) -> bytes:
    data = artifact_store().read(key, size)
    if sha256(data).hexdigest() != expected_hash:
        raise RejectedDocument("Artifact integrity check failed")
    return data


@router.get("/artifacts/{artifact_id}/download")
async def artifact_download(
    assessment_id: UUID, artifact_id: UUID, request: Request, db: DB, user: AssessmentReader
) -> Response:
    artifact = await _ready_artifact(db, user.org_id, assessment_id, artifact_id)
    key, size, checksum, filename = (
        artifact.storage_key,
        artifact.size_bytes,
        artifact.sha256,
        artifact.filename,
    )
    await db.rollback()
    if _transfer_slots.locked():
        raise HTTPException(503, "Evidence transfer capacity reached")
    async with _transfer_slots:
        try:
            data = await to_thread.run_sync(_read, key, size, checksum)
        except Exception:  # noqa: BLE001 - do not leak object storage details
            raise HTTPException(503, "Artifact could not be retrieved") from None

    actor = await get_current_user(request, db)
    require_permission(UserRole(actor.role), ASSESSMENTS_READ)
    await _ready_artifact(db, actor.org_id, assessment_id, artifact_id)
    await log_audit(
        db, actor.org_id, actor.id, "grc.artifact.download", "grc_artifact", str(artifact_id)
    )
    await db.commit()
    return Response(
        data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/artifact-search")
async def search(
    assessment_id: UUID,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    db: DB,
    user: AssessmentReader,
    response: Response,
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
) -> list[SearchResult]:
    context = await load_assessment(db, user.org_id, assessment_id)
    response.headers["Cache-Control"] = "no-store"
    return [
        SearchResult.model_validate(row)
        for row in await search_artifacts(db, context.assessment, q, limit)
    ]
