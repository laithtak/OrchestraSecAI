"""Tenant-owned synthetic catalog drafts and owner-reviewed publication."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from orchestrasecai.api.deps import require_perm
from orchestrasecai.api.grc_catalog_schemas import (
    CatalogApproval,
    CatalogComparison,
    CatalogDocument,
    CatalogDraftOut,
    CatalogDraftSummary,
    PublishedCatalogOut,
)
from orchestrasecai.api.grc_schemas import Page
from orchestrasecai.api.schemas import UserOut
from orchestrasecai.api.services.audit import log_audit
from orchestrasecai.api.v1.grc import DB, Paging
from orchestrasecai.persistence.tables.grc import GrcControl, GrcFramework, GrcFrameworkVersion
from orchestrasecai.persistence.tables.grc_catalog import GrcCatalogDraft, GrcCatalogPublication
from orchestrasecai.security.grc_permissions import CATALOG_DRAFT, CATALOG_MANAGE

router = APIRouter(prefix="/grc/catalog", tags=["grc catalog"])
DraftAuthor = Annotated[UserOut, Depends(require_perm(CATALOG_DRAFT))]
Publisher = Annotated[UserOut, Depends(require_perm(CATALOG_MANAGE))]


def _document_hash(document: dict) -> str:
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(canonical.encode("utf-8")).hexdigest()


def _summary(draft: GrcCatalogDraft, publication: GrcCatalogPublication | None):
    return CatalogDraftSummary(
        id=draft.id,
        framework_key=draft.document["framework_key"],
        version=draft.document["version"],
        sha256=draft.sha256,
        created_by=draft.created_by,
        created_at=draft.created_at,
        published_version_id=publication.version_id if publication else None,
        published_by=publication.published_by if publication else None,
        published_at=publication.published_at if publication else None,
    )


def _detail(draft: GrcCatalogDraft, publication: GrcCatalogPublication | None):
    return CatalogDraftOut(**_summary(draft, publication).model_dump(), document=draft.document)


async def _owned_draft(db: DB, org_id: UUID, draft_id: UUID, *, lock: bool = False):
    query = select(GrcCatalogDraft).where(
        GrcCatalogDraft.id == draft_id, GrcCatalogDraft.org_id == org_id
    )
    if lock:
        query = query.with_for_update()
    draft = await db.scalar(query)
    if draft is None:
        raise HTTPException(404, "Catalog draft not found")
    return draft


@router.post("/drafts", response_model=CatalogDraftOut, status_code=201)
async def create_draft(body: CatalogDocument, db: DB, user: DraftAuthor):
    document = body.model_dump(mode="json", exclude_none=True)
    draft = GrcCatalogDraft(
        org_id=user.org_id,
        document=document,
        sha256=_document_hash(document),
        created_by=user.id,
    )
    db.add(draft)
    await db.flush()
    await log_audit(
        db, user.org_id, user.id, "grc.catalog.draft", "grc_catalog_draft", str(draft.id)
    )
    result = _detail(draft, None)
    await db.commit()
    return result


@router.get("/drafts", response_model=Page[CatalogDraftSummary])
async def list_drafts(db: DB, user: DraftAuthor, page: Paging):
    query = (
        select(GrcCatalogDraft, GrcCatalogPublication)
        .outerjoin(GrcCatalogPublication, GrcCatalogPublication.draft_id == GrcCatalogDraft.id)
        .where(GrcCatalogDraft.org_id == user.org_id)
        .order_by(GrcCatalogDraft.created_at.desc(), GrcCatalogDraft.id)
    )
    rows, total = await page.query(db, query)
    return page.out([_summary(draft, publication) for draft, publication in rows], total)


@router.get("/drafts/{draft_id}", response_model=CatalogDraftOut)
async def get_draft(draft_id: UUID, db: DB, user: DraftAuthor):
    draft = await _owned_draft(db, user.org_id, draft_id)
    publication = await db.get(GrcCatalogPublication, draft.id)
    return _detail(draft, publication)


@router.post("/drafts/{draft_id}/publish", response_model=PublishedCatalogOut, status_code=201)
async def publish_draft(draft_id: UUID, body: CatalogApproval, db: DB, user: Publisher):
    draft = await _owned_draft(db, user.org_id, draft_id, lock=True)
    if draft.created_by == user.id:
        raise HTTPException(409, "An independent owner must publish the catalog draft")
    if draft.sha256 != body.expected_sha256:
        raise HTTPException(409, "Catalog draft digest changed")
    if await db.get(GrcCatalogPublication, draft_id):
        raise HTTPException(409, "Catalog draft is already published")

    document = CatalogDocument.model_validate(draft.document)
    framework = await db.scalar(
        select(GrcFramework)
        .where(GrcFramework.org_id == user.org_id, GrcFramework.key == document.framework_key)
        .with_for_update()
    )
    if framework is None:
        framework = GrcFramework(
            org_id=user.org_id,
            key=document.framework_key,
            name=document.framework_name,
            synthetic=True,
        )
        db.add(framework)
        await db.flush()
    elif framework.name != document.framework_name:
        raise HTTPException(409, "Framework name differs from its published catalog")
    if await db.scalar(
        select(GrcFrameworkVersion.id).where(
            GrcFrameworkVersion.framework_id == framework.id,
            GrcFrameworkVersion.version == document.version,
        )
    ):
        raise HTTPException(409, "Framework version already exists")

    version = GrcFrameworkVersion(
        framework_id=framework.id,
        version=document.version,
        source=document.source,
    )
    db.add(version)
    await db.flush()
    db.add_all(
        GrcControl(
            version_id=version.id,
            code=control.code,
            title=control.title,
            description=control.description,
        )
        for control in document.controls
    )
    await db.flush()
    version.published_at = datetime.now(UTC)
    await db.flush()
    db.add(
        GrcCatalogPublication(
            draft_id=draft.id,
            org_id=user.org_id,
            version_id=version.id,
            published_by=user.id,
        )
    )
    await log_audit(
        db,
        user.org_id,
        user.id,
        "grc.catalog.publish",
        "grc_framework_version",
        str(version.id),
        metadata={"draft_id": str(draft.id), "sha256": draft.sha256},
    )
    result = PublishedCatalogOut(version_id=version.id, sha256=draft.sha256, document=document)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Catalog version was concurrently published") from None
    return result


@router.get("/versions/{version_id}", response_model=PublishedCatalogOut)
async def get_published(version_id: UUID, db: DB, user: DraftAuthor):
    row = (
        await db.execute(
            select(GrcCatalogDraft, GrcCatalogPublication)
            .join(GrcCatalogPublication, GrcCatalogPublication.draft_id == GrcCatalogDraft.id)
            .where(
                GrcCatalogPublication.version_id == version_id,
                GrcCatalogPublication.org_id == user.org_id,
                GrcCatalogDraft.org_id == user.org_id,
            )
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(404, "Catalog version not found")
    draft, publication = row
    return PublishedCatalogOut(
        version_id=publication.version_id, sha256=draft.sha256, document=draft.document
    )


@router.get("/drafts/{draft_id}/compare/{version_id}", response_model=CatalogComparison)
async def compare_draft(draft_id: UUID, version_id: UUID, db: DB, user: DraftAuthor):
    draft = await _owned_draft(db, user.org_id, draft_id)
    baseline = await get_published(version_id, db, user)
    if baseline.document.framework_key != draft.document["framework_key"]:
        raise HTTPException(409, "Catalog versions belong to different frameworks")
    old = {item.code: item for item in baseline.document.controls}
    new = {item.code: item for item in CatalogDocument.model_validate(draft.document).controls}
    return CatalogComparison(
        baseline_version_id=version_id,
        baseline_sha256=baseline.sha256,
        draft_sha256=draft.sha256,
        added=sorted(new.keys() - old.keys()),
        removed=sorted(old.keys() - new.keys()),
        changed=sorted(code for code in old.keys() & new.keys() if old[code] != new[code]),
    )
