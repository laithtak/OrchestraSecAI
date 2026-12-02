"""Durable, tenant-scoped AI proposals for human GRC review."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from orchestrasecai.persistence.base import Base


class GrcProposal(Base):
    __tablename__ = "grc_proposals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "version_id"],
            ["grc_assessments.org_id", "grc_assessments.id", "grc_assessments.version_id"],
            name="fk_grc_proposal_assessment",
        ),
        ForeignKeyConstraint(
            ["version_id", "control_id"],
            ["grc_controls.version_id", "grc_controls.id"],
            name="fk_grc_proposal_control",
        ),
        ForeignKeyConstraint(
            ["org_id", "requested_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_proposal_requester",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')",
            name="ck_grc_proposal_status",
        ),
        CheckConstraint("length(btrim(query)) > 0", name="ck_grc_proposal_query"),
        CheckConstraint("attempts >= 0", name="ck_grc_proposal_attempts"),
        CheckConstraint(
            "(status = 'running' AND lease_token IS NOT NULL AND lease_until IS NOT NULL "
            "AND started_at IS NOT NULL) OR "
            "(status <> 'running' AND lease_token IS NULL AND lease_until IS NULL)",
            name="ck_grc_proposal_lease",
        ),
        CheckConstraint(
            "(status IN ('succeeded', 'failed', 'cancelled')) = (finished_at IS NOT NULL)",
            name="ck_grc_proposal_finished",
        ),
        CheckConstraint(
            "(status = 'succeeded' AND result IS NOT NULL AND jsonb_typeof(result) = 'object' "
            "AND provider_id IS NOT NULL AND length(btrim(provider_id)) > 0 "
            "AND model IS NOT NULL AND length(btrim(model)) > 0 "
            "AND prompt_version IS NOT NULL AND length(btrim(prompt_version)) > 0) OR "
            "(status <> 'succeeded' AND result IS NULL)",
            name="ck_grc_proposal_result",
        ),
        Index("ix_grc_proposals_assessment_created", "org_id", "assessment_id", "created_at", "id"),
        Index("ix_grc_proposals_status_lease", "status", "lease_until"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    version_id: Mapped[UUID]
    control_id: Mapped[UUID]
    requested_by: Mapped[UUID]
    query: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(12), server_default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(server_default="0")
    result: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    provider_id: Mapped[str | None] = mapped_column(String(100))
    model: Mapped[str | None] = mapped_column(String(200))
    prompt_version: Mapped[str | None] = mapped_column(String(100))
    error_code: Mapped[str | None] = mapped_column(String(100))
