"""Transaction-scoped GRC queries and readiness assembly."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from orchestrasecai.api.grc_schemas import (
    AssessmentControlOut,
    AssessmentOut,
    ConclusionOut,
    ControlOut,
    EvidenceOut,
    EvidenceRevisionIn,
    EvidenceRevisionOut,
    ReadinessOut,
    ReviewOut,
)
from orchestrasecai.config import get_settings
from orchestrasecai.domain.grc import ControlAssessment, ControlStatus
from orchestrasecai.domain.grc_frameworks import (
    FrameworkAssessment,
    FrameworkDefinition,
    FrameworkRegistry,
    FrameworkVersion,
)
from orchestrasecai.persistence.tables.grc import (
    GrcAssessment,
    GrcConclusion,
    GrcControl,
    GrcEvidence,
    GrcEvidenceMapping,
    GrcEvidenceRevision,
    GrcFramework,
    GrcFrameworkVersion,
    GrcReview,
)
from orchestrasecai.persistence.tables.grc_artifact import GrcArtifact


@dataclass(frozen=True)
class AssessmentContext:
    assessment: GrcAssessment
    version: GrcFrameworkVersion
    framework: GrcFramework

    def out(self) -> AssessmentOut:
        return AssessmentOut(
            id=self.assessment.id,
            version_id=self.version.id,
            title=self.assessment.title,
            created_by=self.assessment.created_by,
            created_at=self.assessment.created_at,
            framework_name=self.framework.name,
            framework_version=self.version.version,
            synthetic=self.framework.synthetic,
        )


def assessments_for(org_id: UUID):
    return (
        select(GrcAssessment, GrcFrameworkVersion, GrcFramework)
        .join(GrcFrameworkVersion, GrcAssessment.version_id == GrcFrameworkVersion.id)
        .join(GrcFramework, GrcFrameworkVersion.framework_id == GrcFramework.id)
        .where(GrcAssessment.org_id == org_id)
    )


async def load_assessment(
    db: AsyncSession, org_id: UUID, assessment_id: UUID, *, write: bool = False
) -> AssessmentContext:
    # The same parent lock covers all revisions, submissions and reviews. Reports
    # take a shared lock so their multi-query snapshots see a consistent state.
    statement = (
        assessments_for(org_id)
        .where(GrcAssessment.id == assessment_id)
        .with_for_update(of=GrcAssessment, read=not write)
    )
    row = (await db.execute(statement)).one_or_none()
    if row is None:
        raise HTTPException(404, "Assessment not found")
    return AssessmentContext(*row)


async def load_control(db: AsyncSession, version_id: UUID, control_id: UUID) -> GrcControl:
    control = await db.scalar(
        select(GrcControl).where(GrcControl.id == control_id, GrcControl.version_id == version_id)
    )
    if control is None:
        raise HTTPException(404, "Control not found in this framework version")
    return control


async def database_now(db: AsyncSession) -> datetime:
    return (await db.execute(select(func.clock_timestamp()))).scalar_one()


def latest_evidence(assessment: GrcAssessment):
    latest = (
        select(
            GrcEvidenceRevision.evidence_id,
            func.max(GrcEvidenceRevision.revision).label("revision"),
        )
        .where(
            GrcEvidenceRevision.org_id == assessment.org_id,
            GrcEvidenceRevision.assessment_id == assessment.id,
        )
        .group_by(GrcEvidenceRevision.evidence_id)
        .subquery()
    )
    return (
        select(GrcEvidenceRevision)
        .join(
            latest,
            and_(
                latest.c.evidence_id == GrcEvidenceRevision.evidence_id,
                latest.c.revision == GrcEvidenceRevision.revision,
            ),
        )
        .where(
            GrcEvidenceRevision.org_id == assessment.org_id,
            GrcEvidenceRevision.assessment_id == assessment.id,
        )
    )


async def current_revision_ids(
    db: AsyncSession, assessment: GrcAssessment, now: datetime
) -> set[UUID]:
    current = latest_evidence(assessment).with_only_columns(GrcEvidenceRevision.id)
    unavailable = (
        select(GrcArtifact.id)
        .where(
            GrcArtifact.org_id == assessment.org_id,
            GrcArtifact.assessment_id == assessment.id,
            GrcArtifact.evidence_revision_id == GrcEvidenceRevision.id,
            GrcArtifact.status != "ready",
        )
        .exists()
    )
    return set(await db.scalars(current.where(GrcEvidenceRevision.expires_at > now, ~unavailable)))


async def add_evidence_revision(
    db: AsyncSession,
    evidence: GrcEvidence,
    revision: int,
    actor: UUID,
    data: EvidenceRevisionIn,
) -> GrcEvidenceRevision:
    now = await database_now(db)
    record = GrcEvidenceRevision(
        org_id=evidence.org_id,
        assessment_id=evidence.assessment_id,
        evidence_id=evidence.id,
        revision=revision,
        source=data.source,
        description=data.description,
        created_by=actor,
        registered_at=now,
        expires_at=now + timedelta(days=get_settings().grc_evidence_validity_days),
    )
    db.add(record)
    await db.flush()
    return record


def evidence_out(evidence: GrcEvidence, revision: GrcEvidenceRevision) -> EvidenceOut:
    return EvidenceOut(
        id=evidence.id,
        title=evidence.title,
        created_by=evidence.created_by,
        created_at=evidence.created_at,
        current_revision=EvidenceRevisionOut.model_validate(revision),
    )


def conclusions_for(assessment: GrcAssessment):
    return select(GrcConclusion).where(
        GrcConclusion.org_id == assessment.org_id, GrcConclusion.assessment_id == assessment.id
    )


async def conclusion_outputs(
    db: AsyncSession, assessment: GrcAssessment, conclusions: list[GrcConclusion]
) -> dict[UUID, ConclusionOut]:
    if not conclusions:
        return {}
    ids = [item.id for item in conclusions]
    mappings = await db.scalars(
        select(GrcEvidenceMapping)
        .where(
            GrcEvidenceMapping.org_id == assessment.org_id,
            GrcEvidenceMapping.assessment_id == assessment.id,
            GrcEvidenceMapping.conclusion_id.in_(ids),
        )
        .order_by(GrcEvidenceMapping.evidence_revision_id)
    )
    mapped: dict[UUID, list[UUID]] = {item: [] for item in ids}
    for mapping in mappings:
        mapped[mapping.conclusion_id].append(mapping.evidence_revision_id)
    reviews = await db.scalars(
        select(GrcReview).where(
            GrcReview.org_id == assessment.org_id,
            GrcReview.assessment_id == assessment.id,
            GrcReview.conclusion_id.in_(ids),
        )
    )
    approvals = {review.conclusion_id: ReviewOut.model_validate(review) for review in reviews}
    return {
        item.id: ConclusionOut(
            id=item.id,
            control_id=item.control_id,
            revision=item.revision,
            status=item.status,
            rationale=item.rationale,
            submitted_by=item.submitted_by,
            submitted_at=item.submitted_at,
            evidence_revision_ids=mapped[item.id],
            review=approvals.get(item.id),
        )
        for item in conclusions
    }


@dataclass(frozen=True)
class AssessmentSnapshot:
    controls: list[AssessmentControlOut]
    readiness: ReadinessOut


async def assessment_snapshot(db: AsyncSession, context: AssessmentContext) -> AssessmentSnapshot:
    assessment = context.assessment
    controls = list(
        await db.scalars(
            select(GrcControl)
            .where(GrcControl.version_id == context.version.id)
            .order_by(GrcControl.code)
        )
    )
    conclusions = conclusions_for(assessment)
    latest = (
        conclusions.with_only_columns(
            GrcConclusion.control_id, func.max(GrcConclusion.revision).label("revision")
        )
        .group_by(GrcConclusion.control_id)
        .subquery()
    )
    records = list(
        await db.scalars(
            conclusions.join(
                latest,
                and_(
                    latest.c.control_id == GrcConclusion.control_id,
                    latest.c.revision == GrcConclusion.revision,
                ),
            )
        )
    )
    output = await conclusion_outputs(db, assessment, records)
    by_control = {item.control_id: item for item in output.values()}
    current_ids = await current_revision_ids(db, assessment, await database_now(db))

    version = FrameworkVersion(context.framework.key, context.version.version)
    inventory = FrameworkDefinition(version, tuple(control.code for control in controls))
    registry = FrameworkRegistry([inventory])
    rows = []
    scored = []
    for control in controls:
        conclusion = by_control.get(control.id)
        status = ControlAssessment(control.code, ControlStatus.NOT_ASSESSED)
        if conclusion is not None:
            linked = conclusion.evidence_revision_ids
            status = ControlAssessment(
                control_id=control.code,
                status=ControlStatus(conclusion.status),
                approved=bool(conclusion.review and conclusion.review.decision == "approve"),
                evidence_current=bool(linked and current_ids.issuperset(linked)),
            )
            scored.append(FrameworkAssessment(version, status))
        rows.append(
            AssessmentControlOut(
                **ControlOut.model_validate(control).model_dump(),
                effective_status=status.effective_status(),
                conclusion=conclusion,
            )
        )
    result = registry.readiness(version, scored)
    return AssessmentSnapshot(
        controls=rows,
        readiness=ReadinessOut(
            applicable=result.applicable,
            excluded=result.excluded,
            validated=result.validated,
            readiness_percent=result.readiness_percent,
            coverage_percent=result.coverage_percent,
            synthetic=context.framework.synthetic,
        ),
    )
