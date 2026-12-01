"""Assessment-scoped search and artifact freshness checks."""

from uuid import UUID

from sqlalchemy import and_, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from orchestrasecai.api.services.grc import database_now, latest_evidence
from orchestrasecai.persistence.tables.grc import GrcAssessment, GrcEvidenceRevision
from orchestrasecai.persistence.tables.grc_artifact import GrcArtifact, GrcArtifactChunk


async def search_artifacts(
    db: AsyncSession, assessment: GrcAssessment, query: str, limit: int = 10
) -> list[dict]:
    now = await database_now(db)
    current = (
        latest_evidence(assessment)
        .with_only_columns(GrcEvidenceRevision.id)
        .where(GrcEvidenceRevision.expires_at > now)
    )
    search_query = func.plainto_tsquery(literal_column("'simple'::regconfig"), query)
    chunks = GrcArtifactChunk
    statement = (
        select(
            GrcArtifact.id.label("artifact_id"),
            GrcArtifact.evidence_revision_id,
            GrcArtifact.sha256,
            chunks.ordinal,
            chunks.page,
            chunks.section,
            chunks.content.label("text"),
        )
        .join(
            GrcArtifact,
            and_(
                GrcArtifact.org_id == chunks.org_id,
                GrcArtifact.assessment_id == chunks.assessment_id,
                GrcArtifact.id == chunks.artifact_id,
            ),
        )
        .where(
            chunks.org_id == assessment.org_id,
            chunks.assessment_id == assessment.id,
            GrcArtifact.status == "ready",
            GrcArtifact.evidence_revision_id.in_(current),
            chunks.search.op("@@")(search_query),
        )
        .order_by(
            func.ts_rank_cd(chunks.search, search_query).desc(), chunks.artifact_id, chunks.ordinal
        )
        .limit(limit)
    )
    return [dict(row) for row in (await db.execute(statement)).mappings()]


def artifact_scope(org_id: UUID, assessment_id: UUID):
    return (GrcArtifact.org_id == org_id, GrcArtifact.assessment_id == assessment_id)
