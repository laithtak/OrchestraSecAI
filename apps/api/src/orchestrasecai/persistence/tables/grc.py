"""Relational GRC catalog, tenant-owned assessments, and review records."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from orchestrasecai.persistence.base import Base


class GrcFramework(Base):
    __tablename__ = "grc_frameworks"
    __table_args__ = (
        Index(
            "uq_grc_framework_public_key",
            "key",
            unique=True,
            postgresql_where=text("org_id IS NULL"),
        ),
        Index(
            "uq_grc_framework_org_key",
            "org_id",
            "key",
            unique=True,
            postgresql_where=text("org_id IS NOT NULL"),
        ),
        CheckConstraint("org_id IS NULL OR synthetic", name="ck_grc_org_framework_synthetic"),
        CheckConstraint(
            "key <> '' AND key !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_grc_framework_key",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    key: Mapped[str] = mapped_column(String(100))
    org_id: Mapped[UUID | None] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str] = mapped_column(String(200))
    synthetic: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))


class GrcFrameworkVersion(Base):
    __tablename__ = "grc_framework_versions"
    __table_args__ = (
        UniqueConstraint("framework_id", "version", name="uq_grc_framework_version"),
        CheckConstraint(
            "version <> '' AND version !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_grc_framework_version",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    framework_id: Mapped[UUID] = mapped_column(ForeignKey("grc_frameworks.id"))
    version: Mapped[str] = mapped_column(String(100))
    source: Mapped[str] = mapped_column(String(500))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GrcControl(Base):
    __tablename__ = "grc_controls"
    __table_args__ = (
        UniqueConstraint("version_id", "code", name="uq_grc_control_code"),
        UniqueConstraint("version_id", "id", name="uq_grc_control_version_id"),
        CheckConstraint(
            "code <> '' AND code !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_grc_control_code",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    version_id: Mapped[UUID] = mapped_column(ForeignKey("grc_framework_versions.id"))
    code: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)


class GrcAssessment(Base):
    __tablename__ = "grc_assessments"
    __table_args__ = (
        UniqueConstraint("org_id", "id", name="uq_grc_assessment_org_id"),
        UniqueConstraint("org_id", "id", "version_id", name="uq_grc_assessment_org_version"),
        ForeignKeyConstraint(
            ["org_id", "created_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_assessment_creator",
        ),
        Index("ix_grc_assessment_org_created", "org_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    version_id: Mapped[UUID] = mapped_column(ForeignKey("grc_framework_versions.id"))
    title: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GrcEvidence(Base):
    __tablename__ = "grc_evidence"
    __table_args__ = (
        UniqueConstraint("org_id", "assessment_id", "id", name="uq_grc_evidence_assessment_id"),
        ForeignKeyConstraint(
            ["org_id", "assessment_id"],
            ["grc_assessments.org_id", "grc_assessments.id"],
            name="fk_grc_evidence_assessment",
        ),
        ForeignKeyConstraint(
            ["org_id", "created_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_evidence_creator",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    title: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GrcEvidenceRevision(Base):
    __tablename__ = "grc_evidence_revisions"
    __table_args__ = (
        UniqueConstraint("evidence_id", "revision", name="uq_grc_evidence_revision"),
        UniqueConstraint(
            "org_id",
            "assessment_id",
            "evidence_id",
            "id",
            name="uq_grc_revision_evidence_id",
        ),
        UniqueConstraint(
            "org_id",
            "assessment_id",
            "id",
            name="uq_grc_evidence_revision_assessment_id",
        ),
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "evidence_id"],
            ["grc_evidence.org_id", "grc_evidence.assessment_id", "grc_evidence.id"],
            name="fk_grc_revision_evidence",
        ),
        ForeignKeyConstraint(
            ["org_id", "created_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_revision_creator",
        ),
        CheckConstraint("revision > 0", name="ck_grc_evidence_revision_positive"),
        CheckConstraint("expires_at > registered_at", name="ck_grc_evidence_expiry"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    evidence_id: Mapped[UUID]
    revision: Mapped[int]
    source: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(String(4000))
    created_by: Mapped[UUID]
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class GrcConclusion(Base):
    __tablename__ = "grc_conclusions"
    __table_args__ = (
        UniqueConstraint(
            "assessment_id", "control_id", "revision", name="uq_grc_conclusion_revision"
        ),
        UniqueConstraint("org_id", "assessment_id", "id", name="uq_grc_conclusion_assessment_id"),
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "version_id"],
            ["grc_assessments.org_id", "grc_assessments.id", "grc_assessments.version_id"],
            name="fk_grc_conclusion_assessment",
        ),
        ForeignKeyConstraint(
            ["version_id", "control_id"],
            ["grc_controls.version_id", "grc_controls.id"],
            name="fk_grc_conclusion_control",
        ),
        ForeignKeyConstraint(
            ["org_id", "submitted_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_conclusion_submitter",
        ),
        CheckConstraint("revision > 0", name="ck_grc_conclusion_revision_positive"),
        CheckConstraint(
            "status IN ('compliant', 'partially_compliant', 'non_compliant', 'not_applicable')",
            name="ck_grc_conclusion_status",
        ),
        CheckConstraint("length(btrim(rationale)) > 0", name="ck_grc_conclusion_rationale"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    version_id: Mapped[UUID]
    control_id: Mapped[UUID]
    revision: Mapped[int]
    status: Mapped[str] = mapped_column(String(30))
    rationale: Mapped[str] = mapped_column(String(4000))
    submitted_by: Mapped[UUID]
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class GrcEvidenceMapping(Base):
    __tablename__ = "grc_evidence_mappings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "conclusion_id"],
            ["grc_conclusions.org_id", "grc_conclusions.assessment_id", "grc_conclusions.id"],
            name="fk_grc_mapping_conclusion",
        ),
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "evidence_revision_id"],
            [
                "grc_evidence_revisions.org_id",
                "grc_evidence_revisions.assessment_id",
                "grc_evidence_revisions.id",
            ],
            name="fk_grc_mapping_evidence",
        ),
    )

    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    conclusion_id: Mapped[UUID] = mapped_column(primary_key=True)
    evidence_revision_id: Mapped[UUID] = mapped_column(primary_key=True)


class GrcReview(Base):
    __tablename__ = "grc_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "conclusion_id"],
            ["grc_conclusions.org_id", "grc_conclusions.assessment_id", "grc_conclusions.id"],
            name="fk_grc_review_conclusion",
        ),
        ForeignKeyConstraint(
            ["org_id", "reviewed_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_review_reviewer",
        ),
        CheckConstraint("decision IN ('approve', 'reject')", name="ck_grc_review_decision"),
        CheckConstraint("length(btrim(rationale)) > 0", name="ck_grc_review_rationale"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    conclusion_id: Mapped[UUID] = mapped_column(unique=True)
    decision: Mapped[str] = mapped_column(String(20))
    rationale: Mapped[str] = mapped_column(String(4000))
    reviewed_by: Mapped[UUID]
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class GrcRemediation(Base):
    __tablename__ = "grc_remediations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "version_id"],
            ["grc_assessments.org_id", "grc_assessments.id", "grc_assessments.version_id"],
            name="fk_grc_remediation_assessment",
        ),
        ForeignKeyConstraint(
            ["version_id", "control_id"],
            ["grc_controls.version_id", "grc_controls.id"],
            name="fk_grc_remediation_control",
        ),
        ForeignKeyConstraint(
            ["org_id", "created_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_remediation_creator",
        ),
        CheckConstraint("status IN ('open', 'done')", name="ck_grc_remediation_status"),
        Index("ix_grc_remediation_assessment", "org_id", "assessment_id", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    version_id: Mapped[UUID]
    control_id: Mapped[UUID]
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), server_default="open")
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
