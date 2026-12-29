"""Organization-scoped governance, risk and compliance API."""

import csv
from io import StringIO
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from orchestrasecai.api.deps import get_current_user, require_perm
from orchestrasecai.api.grc_schemas import (
    AssessmentControlOut,
    AssessmentIn,
    AssessmentOut,
    Capabilities,
    ConclusionIn,
    ConclusionOut,
    ControlOut,
    EvidenceIn,
    EvidenceOut,
    EvidenceRevisionIn,
    EvidenceRevisionOut,
    FrameworkOut,
    Page,
    ReadinessOut,
    RemediationIn,
    RemediationOut,
    RemediationUpdate,
    ReviewIn,
    ReviewOut,
    VersionOut,
)
from orchestrasecai.api.schemas import UserOut
from orchestrasecai.api.services.grc import (
    AssessmentContext,
    add_evidence_revision,
    assessment_snapshot,
    assessments_for,
    conclusion_outputs,
    conclusions_for,
    current_revision_ids,
    database_now,
    evidence_out,
    latest_evidence,
    load_assessment,
    load_control,
)
from orchestrasecai.domain.grc import ControlStatus
from orchestrasecai.persistence.session import get_db
from orchestrasecai.persistence.tables.core import UserRole
from orchestrasecai.persistence.tables.grc import (
    GrcAssessment,
    GrcConclusion,
    GrcControl,
    GrcEvidence,
    GrcEvidenceMapping,
    GrcEvidenceRevision,
    GrcFramework,
    GrcFrameworkVersion,
    GrcRemediation,
    GrcReview,
)
from orchestrasecai.security import grc_permissions as perms
from orchestrasecai.security.rbac import require_permission

router = APIRouter(prefix="/grc", tags=["grc"])
assessment_router = APIRouter(prefix="/assessments/{assessment_id}")

DB = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[UserOut, Depends(get_current_user)]
FrameworkReader = Annotated[UserOut, Depends(require_perm(perms.FRAMEWORKS_READ))]
AssessmentReader = Annotated[UserOut, Depends(require_perm(perms.ASSESSMENTS_READ))]
AssessmentCreator = Annotated[UserOut, Depends(require_perm(perms.ASSESSMENTS_CREATE))]
EvidenceWriter = Annotated[UserOut, Depends(require_perm(perms.EVIDENCE_WRITE))]
ConclusionWriter = Annotated[UserOut, Depends(require_perm(perms.CONCLUSIONS_WRITE))]
Reviewer = Annotated[UserOut, Depends(require_perm(perms.REVIEWS_WRITE))]
RemediationWriter = Annotated[UserOut, Depends(require_perm(perms.REMEDIATION_WRITE))]
AuditReader = Annotated[UserOut, Depends(require_perm(perms.AUDIT_READ))]


class Pagination:
    def __init__(
        self,
        offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ) -> None:
        self.offset = offset
        self.limit = limit

    def out[T](self, items: list[T], total: int) -> Page[T]:
        return Page(items=items, offset=self.offset, limit=self.limit, total=total)

    async def query(self, db: AsyncSession, statement):
        total = await db.scalar(
            select(func.count()).select_from(statement.order_by(None).subquery())
        )
        rows = await db.execute(statement.offset(self.offset).limit(self.limit))
        return rows, total


Paging = Annotated[Pagination, Depends()]


async def commit_response[T](db: AsyncSession, response: T) -> T:
    # A successful mutation must be committed before the response is sent.
    # The shared DB dependency still rolls back if an earlier operation fails.
    await db.commit()
    return response


def visible_framework(org_id: UUID):
    return or_(GrcFramework.org_id.is_(None), GrcFramework.org_id == org_id)


async def published_version(
    db: AsyncSession, version_id: UUID, org_id: UUID
) -> tuple[GrcFrameworkVersion, GrcFramework]:
    row = (
        await db.execute(
            select(GrcFrameworkVersion, GrcFramework)
            .join(GrcFramework, GrcFramework.id == GrcFrameworkVersion.framework_id)
            .where(
                GrcFrameworkVersion.id == version_id,
                visible_framework(org_id),
                GrcFrameworkVersion.published_at.is_not(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(404, "Framework version not found")
    return row[0], row[1]


@router.get("/capabilities")
async def capabilities(user: CurrentUser) -> Capabilities:
    return Capabilities(permissions=sorted(perms.GRC_ROLE_PERMISSIONS[UserRole(user.role)]))


@router.get("/frameworks")
async def frameworks(db: DB, user: FrameworkReader, page: Paging) -> Page[FrameworkOut]:
    published = (
        select(GrcFrameworkVersion.id)
        .where(
            GrcFrameworkVersion.framework_id == GrcFramework.id,
            GrcFrameworkVersion.published_at.is_not(None),
        )
        .exists()
    )
    rows, total = await page.query(
        db,
        select(GrcFramework)
        .where(published, visible_framework(user.org_id))
        .order_by(GrcFramework.key, GrcFramework.id),
    )
    return page.out([FrameworkOut.model_validate(record) for record in rows.scalars()], total)


@router.get("/frameworks/{framework_id}/versions")
async def framework_versions(
    framework_id: UUID, db: DB, user: FrameworkReader, page: Paging
) -> Page[VersionOut]:
    rows, total = await page.query(
        db,
        select(GrcFrameworkVersion)
        .join(GrcFramework, GrcFrameworkVersion.framework_id == GrcFramework.id)
        .where(
            visible_framework(user.org_id),
            GrcFrameworkVersion.framework_id == framework_id,
            GrcFrameworkVersion.published_at.is_not(None),
        )
        .order_by(GrcFrameworkVersion.published_at.desc(), GrcFrameworkVersion.id),
    )
    if total == 0:
        raise HTTPException(404, "Framework not found")
    return page.out([VersionOut.model_validate(record) for record in rows.scalars()], total)


@router.get("/versions/{version_id}/controls")
async def framework_controls(
    version_id: UUID, db: DB, user: FrameworkReader, page: Paging
) -> Page[ControlOut]:
    await published_version(db, version_id, user.org_id)
    rows, total = await page.query(
        db, select(GrcControl).where(GrcControl.version_id == version_id).order_by(GrcControl.code)
    )
    return page.out([ControlOut.model_validate(record) for record in rows.scalars()], total)


@router.get("/assessments")
async def assessments(db: DB, user: AssessmentReader, page: Paging) -> Page[AssessmentOut]:
    rows, total = await page.query(
        db, assessments_for(user.org_id).order_by(GrcAssessment.created_at.desc(), GrcAssessment.id)
    )
    return page.out([AssessmentContext(*record).out() for record in rows], total)


@router.post("/assessments", status_code=201)
async def create_assessment(body: AssessmentIn, db: DB, user: AssessmentCreator) -> AssessmentOut:
    version, framework = await published_version(db, body.version_id, user.org_id)
    assessment = GrcAssessment(
        org_id=user.org_id, version_id=version.id, title=body.title, created_by=user.id
    )
    db.add(assessment)
    await db.flush()
    return await commit_response(db, AssessmentContext(assessment, version, framework).out())


@assessment_router.get("")
async def get_assessment(assessment_id: UUID, db: DB, user: AssessmentReader) -> AssessmentOut:
    return (await load_assessment(db, user.org_id, assessment_id)).out()


@assessment_router.get("/readiness")
async def readiness(assessment_id: UUID, db: DB, user: AssessmentReader) -> ReadinessOut:
    context = await load_assessment(db, user.org_id, assessment_id)
    return (await assessment_snapshot(db, context)).readiness


def csv_cell(value: object) -> str:
    """Keep tenant-provided text from becoming spreadsheet formulas."""
    cell = "" if value is None else str(value)
    if cell.lstrip().startswith(("=", "+", "-", "@")) or cell.startswith(("\t", "\r", "\n")):
        return "'" + cell
    return cell


@assessment_router.get("/export.csv")
async def export_assessment_csv(assessment_id: UUID, db: DB, user: AssessmentReader) -> Response:
    """Export the current, server-scored control inventory for audit review."""
    context = await load_assessment(db, user.org_id, assessment_id)
    snapshot = await assessment_snapshot(db, context)
    generated_at = await database_now(db)
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        (
            "assessment_id",
            "assessment_title",
            "framework",
            "framework_version",
            "synthetic",
            "generated_at",
            "readiness_percent",
            "coverage_percent",
            "control_code",
            "control_title",
            "effective_status",
            "conclusion_id",
            "conclusion_status",
            "evidence_revision_ids",
            "review_decision",
        )
    )
    for control in snapshot.controls:
        conclusion = control.conclusion
        writer.writerow(
            tuple(
                map(
                    csv_cell,
                    (
                        context.assessment.id,
                        context.assessment.title,
                        context.framework.name,
                        context.version.version,
                        context.framework.synthetic,
                        generated_at.isoformat(),
                        snapshot.readiness.readiness_percent,
                        snapshot.readiness.coverage_percent,
                        control.code,
                        control.title,
                        control.effective_status.value,
                        conclusion.id if conclusion else None,
                        conclusion.status if conclusion else None,
                        " ".join(str(item) for item in conclusion.evidence_revision_ids)
                        if conclusion
                        else None,
                        conclusion.review.decision if conclusion and conclusion.review else None,
                    ),
                )
            )
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="assessment-{assessment_id}.csv"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@assessment_router.get("/controls")
async def assessment_controls(
    assessment_id: UUID, db: DB, user: AssessmentReader, page: Paging
) -> Page[AssessmentControlOut]:
    context = await load_assessment(db, user.org_id, assessment_id)
    rows = (await assessment_snapshot(db, context)).controls
    return page.out(rows[page.offset : page.offset + page.limit], len(rows))


@assessment_router.get("/gaps")
async def assessment_gaps(
    assessment_id: UUID, db: DB, user: AssessmentReader, page: Paging
) -> Page[AssessmentControlOut]:
    context = await load_assessment(db, user.org_id, assessment_id)
    snapshot = await assessment_snapshot(db, context)
    rows = [
        row
        for row in snapshot.controls
        if row.effective_status not in {ControlStatus.COMPLIANT, ControlStatus.NOT_APPLICABLE}
    ]
    return page.out(rows[page.offset : page.offset + page.limit], len(rows))


@assessment_router.get("/history")
async def assessment_history(
    assessment_id: UUID, db: DB, user: AuditReader, page: Paging
) -> Page[ConclusionOut]:
    context = await load_assessment(db, user.org_id, assessment_id)
    rows, total = await page.query(
        db,
        conclusions_for(context.assessment).order_by(
            GrcConclusion.submitted_at.desc(), GrcConclusion.id
        ),
    )
    output = await conclusion_outputs(db, context.assessment, list(rows.scalars()))
    return page.out(list(output.values()), total)


def evidence_scope(assessment: GrcAssessment):
    return (GrcEvidence.org_id == assessment.org_id, GrcEvidence.assessment_id == assessment.id)


@assessment_router.get("/evidence")
async def list_evidence(
    assessment_id: UUID, db: DB, user: AssessmentReader, page: Paging
) -> Page[EvidenceOut]:
    context = await load_assessment(db, user.org_id, assessment_id)
    revision = aliased(GrcEvidenceRevision, latest_evidence(context.assessment).subquery())
    rows, total = await page.query(
        db,
        select(GrcEvidence, revision)
        .join(
            revision,
            and_(
                revision.evidence_id == GrcEvidence.id,
                revision.org_id == GrcEvidence.org_id,
                revision.assessment_id == GrcEvidence.assessment_id,
            ),
        )
        .where(*evidence_scope(context.assessment))
        .order_by(GrcEvidence.created_at.desc(), GrcEvidence.id),
    )
    return page.out([evidence_out(*row) for row in rows], total)


@assessment_router.post("/evidence", status_code=201)
async def register_evidence(
    assessment_id: UUID, body: EvidenceIn, db: DB, user: EvidenceWriter
) -> EvidenceOut:
    await load_assessment(db, user.org_id, assessment_id, write=True)
    evidence = GrcEvidence(
        org_id=user.org_id, assessment_id=assessment_id, title=body.title, created_by=user.id
    )
    db.add(evidence)
    await db.flush()
    revision = await add_evidence_revision(db, evidence, 1, user.id, body)
    return await commit_response(db, evidence_out(evidence, revision))


async def find_evidence(
    db: AsyncSession, assessment: GrcAssessment, evidence_id: UUID
) -> GrcEvidence:
    evidence = await db.scalar(
        select(GrcEvidence).where(*evidence_scope(assessment), GrcEvidence.id == evidence_id)
    )
    if evidence is None:
        raise HTTPException(404, "Evidence not found")
    return evidence


@assessment_router.get("/evidence/{evidence_id}/revisions")
async def list_evidence_revisions(
    assessment_id: UUID, evidence_id: UUID, db: DB, user: AssessmentReader, page: Paging
) -> Page[EvidenceRevisionOut]:
    context = await load_assessment(db, user.org_id, assessment_id)
    await find_evidence(db, context.assessment, evidence_id)
    rows, total = await page.query(
        db,
        select(GrcEvidenceRevision)
        .where(
            GrcEvidenceRevision.org_id == user.org_id,
            GrcEvidenceRevision.assessment_id == assessment_id,
            GrcEvidenceRevision.evidence_id == evidence_id,
        )
        .order_by(GrcEvidenceRevision.revision.desc()),
    )
    return page.out(
        [EvidenceRevisionOut.model_validate(record) for record in rows.scalars()], total
    )


@assessment_router.post("/evidence/{evidence_id}/revisions", status_code=201)
async def revise_evidence(
    assessment_id: UUID, evidence_id: UUID, body: EvidenceRevisionIn, db: DB, user: EvidenceWriter
) -> EvidenceOut:
    context = await load_assessment(db, user.org_id, assessment_id, write=True)
    evidence = await find_evidence(db, context.assessment, evidence_id)
    current = (
        await db.scalars(
            latest_evidence(context.assessment).where(
                GrcEvidenceRevision.evidence_id == evidence_id
            )
        )
    ).one()
    revision = await add_evidence_revision(db, evidence, current.revision + 1, user.id, body)
    return await commit_response(db, evidence_out(evidence, revision))


@assessment_router.post("/controls/{control_id}/conclusions", status_code=201)
async def submit_conclusion(
    assessment_id: UUID, control_id: UUID, body: ConclusionIn, db: DB, user: ConclusionWriter
) -> ConclusionOut:
    context = await load_assessment(db, user.org_id, assessment_id, write=True)
    await load_control(db, context.version.id, control_id)
    if body.evidence_revision_ids:
        found = set(
            await db.scalars(
                select(GrcEvidenceRevision.id).where(
                    GrcEvidenceRevision.org_id == user.org_id,
                    GrcEvidenceRevision.assessment_id == assessment_id,
                    GrcEvidenceRevision.id.in_(body.evidence_revision_ids),
                )
            )
        )
        if not found.issuperset(body.evidence_revision_ids):
            raise HTTPException(404, "Evidence revision not found in this assessment")
        current = await current_revision_ids(db, context.assessment, await database_now(db))
        if not current.issuperset(found):
            raise HTTPException(409, "Linked evidence has expired or been superseded")

    current_revision = await db.scalar(
        conclusions_for(context.assessment)
        .with_only_columns(func.max(GrcConclusion.revision))
        .where(GrcConclusion.control_id == control_id)
    )
    conclusion = GrcConclusion(
        org_id=user.org_id,
        assessment_id=assessment_id,
        version_id=context.version.id,
        control_id=control_id,
        revision=(current_revision or 0) + 1,
        status=body.status,
        rationale=body.rationale,
        submitted_by=user.id,
    )
    db.add(conclusion)
    await db.flush()
    db.add_all(
        [
            GrcEvidenceMapping(
                org_id=user.org_id,
                assessment_id=assessment_id,
                conclusion_id=conclusion.id,
                evidence_revision_id=revision_id,
            )
            for revision_id in body.evidence_revision_ids
        ]
    )
    await db.flush()
    output = (await conclusion_outputs(db, context.assessment, [conclusion]))[conclusion.id]
    return await commit_response(db, output)


@assessment_router.post("/conclusions/{conclusion_id}/review", status_code=201)
async def review_conclusion(
    assessment_id: UUID, conclusion_id: UUID, body: ReviewIn, db: DB, user: Reviewer
) -> ReviewOut:
    if body.decision == "approve":
        require_permission(UserRole(user.role), perms.CONCLUSIONS_APPROVE)
    context = await load_assessment(db, user.org_id, assessment_id, write=True)
    scope = conclusions_for(context.assessment)
    conclusion = await db.scalar(scope.where(GrcConclusion.id == conclusion_id))
    if conclusion is None:
        raise HTTPException(404, "Conclusion not found")
    if conclusion.submitted_by == user.id:
        raise HTTPException(403, "Review requires a different organizational user")
    latest = await db.scalar(
        scope.where(GrcConclusion.control_id == conclusion.control_id)
        .order_by(GrcConclusion.revision.desc())
        .limit(1)
    )
    output = (await conclusion_outputs(db, context.assessment, [conclusion]))[conclusion.id]
    if latest.id != conclusion.id or output.review:
        raise HTTPException(409, "Conclusion was superseded or already reviewed")
    if body.decision == "approve" and conclusion.status != "not_applicable":
        linked = output.evidence_revision_ids
        current = await current_revision_ids(db, context.assessment, await database_now(db))
        if not linked or not current.issuperset(linked):
            raise HTTPException(409, "Linked evidence has expired or been superseded")
    review = GrcReview(
        org_id=user.org_id,
        assessment_id=assessment_id,
        conclusion_id=conclusion_id,
        decision=body.decision,
        rationale=body.rationale,
        reviewed_by=user.id,
    )
    db.add(review)
    await db.flush()
    return await commit_response(db, ReviewOut.model_validate(review))


@assessment_router.get("/remediations")
async def remediations(
    assessment_id: UUID, db: DB, user: AssessmentReader, page: Paging
) -> Page[RemediationOut]:
    await load_assessment(db, user.org_id, assessment_id)
    rows, total = await page.query(
        db,
        select(GrcRemediation)
        .where(GrcRemediation.org_id == user.org_id, GrcRemediation.assessment_id == assessment_id)
        .order_by(GrcRemediation.created_at.desc(), GrcRemediation.id),
    )
    return page.out([RemediationOut.model_validate(record) for record in rows.scalars()], total)


@assessment_router.post("/remediations", status_code=201)
async def create_remediation(
    assessment_id: UUID, body: RemediationIn, db: DB, user: RemediationWriter
) -> RemediationOut:
    context = await load_assessment(db, user.org_id, assessment_id, write=True)
    await load_control(db, context.version.id, body.control_id)
    record = GrcRemediation(
        org_id=user.org_id,
        assessment_id=assessment_id,
        version_id=context.version.id,
        control_id=body.control_id,
        title=body.title,
        status="open",
        created_by=user.id,
    )
    db.add(record)
    await db.flush()
    return await commit_response(db, RemediationOut.model_validate(record))


@assessment_router.patch("/remediations/{remediation_id}")
async def update_remediation(
    assessment_id: UUID,
    remediation_id: UUID,
    body: RemediationUpdate,
    db: DB,
    user: RemediationWriter,
) -> RemediationOut:
    await load_assessment(db, user.org_id, assessment_id, write=True)
    record = await db.scalar(
        select(GrcRemediation).where(
            GrcRemediation.org_id == user.org_id,
            GrcRemediation.assessment_id == assessment_id,
            GrcRemediation.id == remediation_id,
        )
    )
    if record is None:
        raise HTTPException(404, "Remediation not found")
    record.status = body.status
    await db.flush()
    return await commit_response(db, RemediationOut.model_validate(record))


router.include_router(assessment_router)
