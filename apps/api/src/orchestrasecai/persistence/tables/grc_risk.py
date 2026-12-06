"""Tenant-owned risk register and append-only decision history."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from orchestrasecai.persistence.base import Base


class GrcRisk(Base):
    __tablename__ = "grc_risks"
    __table_args__ = (
        UniqueConstraint("org_id", "id", name="uq_grc_risk_org_id"),
        ForeignKeyConstraint(
            ["org_id", "owner_id"], ["users.org_id", "users.id"], name="fk_grc_risk_owner"
        ),
        ForeignKeyConstraint(
            ["org_id", "created_by"], ["users.org_id", "users.id"], name="fk_grc_risk_creator"
        ),
        ForeignKeyConstraint(
            ["org_id", "asset_id"],
            ["scan_targets.org_id", "scan_targets.id"],
            name="fk_grc_risk_asset",
        ),
        ForeignKeyConstraint(
            ["org_id", "assessment_id"],
            ["grc_assessments.org_id", "grc_assessments.id"],
            name="fk_grc_risk_assessment",
        ),
        ForeignKeyConstraint(
            ["org_id", "accepted_by"], ["users.org_id", "users.id"], name="fk_grc_risk_acceptor"
        ),
        CheckConstraint(
            "likelihood BETWEEN 1 AND 5 AND impact BETWEEN 1 AND 5 AND residual_likelihood BETWEEN 1 AND 5 AND residual_impact BETWEEN 1 AND 5",
            name="ck_grc_risk_scores",
        ),
        Index("ix_grc_risk_org_created", "org_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    owner_id: Mapped[UUID]
    asset_id: Mapped[UUID | None]
    assessment_id: Mapped[UUID | None]
    created_by: Mapped[UUID]
    likelihood: Mapped[int] = mapped_column(Integer)
    impact: Mapped[int] = mapped_column(Integer)
    residual_likelihood: Mapped[int] = mapped_column(Integer)
    residual_impact: Mapped[int] = mapped_column(Integer)
    treatment: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    accepted_by: Mapped[UUID | None]
    acceptance_rationale: Mapped[str | None] = mapped_column(Text)
    acceptance_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class GrcRiskEvent(Base):
    __tablename__ = "grc_risk_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "risk_id"],
            ["grc_risks.org_id", "grc_risks.id"],
            name="fk_grc_risk_event_risk",
        ),
        ForeignKeyConstraint(
            ["org_id", "actor_id"], ["users.org_id", "users.id"], name="fk_grc_risk_event_actor"
        ),
        UniqueConstraint("risk_id", "version", name="uq_grc_risk_event_version"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID]
    risk_id: Mapped[UUID]
    version: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[UUID]
    rationale: Mapped[str | None] = mapped_column(Text)
    snapshot: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
