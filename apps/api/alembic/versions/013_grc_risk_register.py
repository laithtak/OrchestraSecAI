"""Add tenant-owned risk register and event history.

Revision ID: 013_grc_risk_register
Revises: 012_artifact_table_rows
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "013_grc_risk_register"
down_revision: str | None = "012_artifact_table_rows"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "grc_risks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("owner_id", UUID(as_uuid=True), nullable=False),
        sa.Column("asset_id", UUID(as_uuid=True)),
        sa.Column("assessment_id", UUID(as_uuid=True)),
        sa.Column("created_by", UUID(as_uuid=True), nullable=False),
        sa.Column("likelihood", sa.Integer, nullable=False),
        sa.Column("impact", sa.Integer, nullable=False),
        sa.Column("residual_likelihood", sa.Integer, nullable=False),
        sa.Column("residual_impact", sa.Integer, nullable=False),
        sa.Column("treatment", sa.Text, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("accepted_by", UUID(as_uuid=True)),
        sa.Column("acceptance_rationale", sa.Text),
        sa.Column("acceptance_expires_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("org_id", "id", name="uq_grc_risk_org_id"),
        sa.ForeignKeyConstraint(
            ["org_id", "owner_id"], ["users.org_id", "users.id"], name="fk_grc_risk_owner"
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "created_by"], ["users.org_id", "users.id"], name="fk_grc_risk_creator"
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "asset_id"],
            ["scan_targets.org_id", "scan_targets.id"],
            name="fk_grc_risk_asset",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id"],
            ["grc_assessments.org_id", "grc_assessments.id"],
            name="fk_grc_risk_assessment",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "accepted_by"], ["users.org_id", "users.id"], name="fk_grc_risk_acceptor"
        ),
        sa.CheckConstraint(
            "likelihood BETWEEN 1 AND 5 AND impact BETWEEN 1 AND 5 AND residual_likelihood BETWEEN 1 AND 5 AND residual_impact BETWEEN 1 AND 5",
            name="ck_grc_risk_scores",
        ),
    )
    op.create_index("ix_grc_risk_org_created", "grc_risks", ["org_id", "created_at", "id"])
    op.create_table(
        "grc_risk_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", UUID(as_uuid=True), nullable=False),
        sa.Column("risk_id", UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("actor_id", UUID(as_uuid=True), nullable=False),
        sa.Column("rationale", sa.Text),
        sa.Column("snapshot", JSONB, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "risk_id"],
            ["grc_risks.org_id", "grc_risks.id"],
            name="fk_grc_risk_event_risk",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "actor_id"], ["users.org_id", "users.id"], name="fk_grc_risk_event_actor"
        ),
        sa.UniqueConstraint("risk_id", "version", name="uq_grc_risk_event_version"),
    )


def downgrade() -> None:
    op.drop_table("grc_risk_events")
    op.drop_index("ix_grc_risk_org_created", table_name="grc_risks")
    op.drop_table("grc_risks")
