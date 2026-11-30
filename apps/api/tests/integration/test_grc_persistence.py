"""PostgreSQL constraints around catalog publication and assessment history."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, insert, select, text, update
from sqlalchemy.exc import IntegrityError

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


async def _reject(db, statement, error):
    with pytest.raises(IntegrityError, match=error):
        async with db.begin_nested():
            await db.execute(statement)


async def _demo_version(db):
    return (
        await db.execute(
            select(GrcFrameworkVersion)
            .join(GrcFramework, GrcFramework.id == GrcFrameworkVersion.framework_id)
            .where(GrcFramework.key == "demo-grc", GrcFrameworkVersion.version == "1")
        )
    ).scalar_one()


async def test_published_catalog_inventory_is_immutable(db_factory, tenant_a):
    async with db_factory() as db:
        version = await _demo_version(db)
        assert version.published_at is not None
        controls = await db.scalars(
            select(GrcControl).where(GrcControl.version_id == version.id).order_by(GrcControl.code)
        )
        assert [control.code for control in controls] == ["DEMO-01", "DEMO-02", "DEMO-03"]

        published_controls = GrcControl.version_id == version.id
        await _reject(db, delete(GrcControl).where(published_controls), "draft version")
        await _reject(
            db,
            update(GrcFrameworkVersion)
            .where(GrcFrameworkVersion.id == version.id)
            .values(source="changed"),
            "immutable",
        )
        await _reject(
            db,
            insert(GrcControl).values(
                version_id=version.id, code="LATE", title="Late control", description="Blocked"
            ),
            "draft version",
        )

        draft = await db.scalar(
            insert(GrcFrameworkVersion)
            .values(framework_id=version.framework_id, version=uuid4().hex, source="test")
            .returning(GrcFrameworkVersion.id)
        )
        publish = (
            update(GrcFrameworkVersion)
            .where(GrcFrameworkVersion.id == draft)
            .values(published_at=datetime.now(UTC))
        )
        await _reject(db, publish, "require controls")
        await _reject(
            db,
            insert(GrcAssessment).values(
                org_id=tenant_a.org_id,
                version_id=draft,
                created_by=tenant_a.users["analyst"],
                title="Draft inventory",
            ),
            "published framework version",
        )
        await db.execute(
            insert(GrcControl).values(
                version_id=draft, code="DEMO-01", title="Test", description="One control"
            )
        )
        await db.execute(publish)
        await _reject(db, publish, "immutable")


async def test_assessment_history_enforces_scope_and_review_integrity(
    db_factory, tenant_a, tenant_b
):
    async with db_factory() as db:
        version = await _demo_version(db)
        control_id = await db.scalar(
            select(GrcControl.id).where(
                GrcControl.version_id == version.id, GrcControl.code == "DEMO-01"
            )
        )
        assessment_a = await db.scalar(
            insert(GrcAssessment)
            .values(
                org_id=tenant_a.org_id,
                version_id=version.id,
                created_by=tenant_a.users["analyst"],
                title="Assessment A",
            )
            .returning(GrcAssessment.id)
        )
        await _reject(
            db,
            insert(GrcAssessment).values(
                org_id=tenant_a.org_id,
                version_id=version.id,
                created_by=tenant_b.users["analyst"],
                title="Forged actor",
            ),
            "fk_grc_assessment_creator",
        )
        other_version_id = await db.scalar(
            insert(GrcFrameworkVersion)
            .values(framework_id=version.framework_id, version=uuid4().hex, source="test")
            .returning(GrcFrameworkVersion.id)
        )
        other_control_id = await db.scalar(
            insert(GrcControl)
            .values(version_id=other_version_id, code="DEMO-01", title="Other", description="Other")
            .returning(GrcControl.id)
        )
        conclusion = insert(GrcConclusion).values(
            org_id=tenant_a.org_id,
            assessment_id=assessment_a,
            version_id=version.id,
            control_id=control_id,
            revision=1,
            status="compliant",
            rationale="Test evidence",
            submitted_by=tenant_a.users["analyst"],
        )
        await _reject(
            db, conclusion.values(control_id=other_control_id), "fk_grc_conclusion_control"
        )
        await _reject(db, conclusion.values(status="approved"), "ck_grc_conclusion_status")
        conclusion_id = await db.scalar(conclusion.returning(GrcConclusion.id))
        await _reject(db, conclusion, "uq_grc_conclusion_revision")

        assessment_b = await db.scalar(
            insert(GrcAssessment)
            .values(
                org_id=tenant_b.org_id,
                version_id=version.id,
                created_by=tenant_b.users["analyst"],
                title="Assessment B",
            )
            .returning(GrcAssessment.id)
        )
        evidence_b = await db.scalar(
            insert(GrcEvidence)
            .values(
                org_id=tenant_b.org_id,
                assessment_id=assessment_b,
                created_by=tenant_b.users["analyst"],
                title="Tenant B evidence",
            )
            .returning(GrcEvidence.id)
        )
        now = datetime.now(UTC)
        revision = insert(GrcEvidenceRevision).values(
            org_id=tenant_b.org_id,
            assessment_id=assessment_b,
            evidence_id=evidence_b,
            revision=1,
            source="synthetic",
            description="Evidence metadata",
            created_by=tenant_b.users["analyst"],
            registered_at=now,
            expires_at=now + timedelta(days=1),
        )
        await _reject(db, revision.values(expires_at=now), "ck_grc_evidence_expiry")
        revision_b = await db.scalar(revision.returning(GrcEvidenceRevision.id))
        await _reject(db, revision, "uq_grc_evidence_revision")

        mapping = insert(GrcEvidenceMapping).values(
            org_id=tenant_a.org_id,
            assessment_id=assessment_a,
            conclusion_id=conclusion_id,
            evidence_revision_id=revision_b,
        )
        await _reject(db, mapping, "fk_grc_mapping_evidence")

        review = insert(GrcReview).values(
            org_id=tenant_a.org_id,
            assessment_id=assessment_a,
            conclusion_id=conclusion_id,
            decision="approve",
            rationale="Independent check",
            reviewed_by=tenant_a.users["owner"],
        )
        await _reject(db, review.values(reviewed_by=tenant_a.users["analyst"]), "own conclusions")
        await db.execute(review)
        await _reject(db, review, "grc_reviews_conclusion_id_key")
        await _reject(db, mapping, "frozen at review")
        await _reject(
            db, delete(GrcReview).where(GrcReview.conclusion_id == conclusion_id), "append-only"
        )
        await _reject(db, text("TRUNCATE TABLE grc_reviews"), "append-only")
