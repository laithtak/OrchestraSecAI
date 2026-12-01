"""Persist durable GRC proposal requests and validated output provenance.

Revision ID: 008_grc_proposals
Revises: 007_grc_artifacts
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "008_grc_proposals"
down_revision: str | None = "007_grc_artifacts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "grc_proposals",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("assessment_id", sa.UUID(), nullable=False),
        sa.Column("version_id", sa.UUID(), nullable=False),
        sa.Column("control_id", sa.UUID(), nullable=False),
        sa.Column("requested_by", sa.UUID(), nullable=False),
        sa.Column("query", sa.String(500), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="queued"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("lease_token", sa.UUID()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("result", postgresql.JSONB(none_as_null=True)),
        sa.Column("provider_id", sa.String(100)),
        sa.Column("model", sa.String(200)),
        sa.Column("prompt_version", sa.String(100)),
        sa.Column("error_code", sa.String(100)),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "version_id"],
            ["grc_assessments.org_id", "grc_assessments.id", "grc_assessments.version_id"],
            name="fk_grc_proposal_assessment",
        ),
        sa.ForeignKeyConstraint(
            ["version_id", "control_id"],
            ["grc_controls.version_id", "grc_controls.id"],
            name="fk_grc_proposal_control",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "requested_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_proposal_requester",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')",
            name="ck_grc_proposal_status",
        ),
        sa.CheckConstraint("length(btrim(query)) > 0", name="ck_grc_proposal_query"),
        sa.CheckConstraint("attempts >= 0", name="ck_grc_proposal_attempts"),
        sa.CheckConstraint(
            "(status = 'running' AND lease_token IS NOT NULL AND lease_until IS NOT NULL "
            "AND started_at IS NOT NULL) OR "
            "(status <> 'running' AND lease_token IS NULL AND lease_until IS NULL)",
            name="ck_grc_proposal_lease",
        ),
        sa.CheckConstraint(
            "(status IN ('succeeded', 'failed', 'cancelled')) = (finished_at IS NOT NULL)",
            name="ck_grc_proposal_finished",
        ),
        sa.CheckConstraint(
            "(status = 'succeeded' AND result IS NOT NULL AND jsonb_typeof(result) = 'object' "
            "AND provider_id IS NOT NULL AND length(btrim(provider_id)) > 0 "
            "AND model IS NOT NULL AND length(btrim(model)) > 0 "
            "AND prompt_version IS NOT NULL AND length(btrim(prompt_version)) > 0) OR "
            "(status <> 'succeeded' AND result IS NULL)",
            name="ck_grc_proposal_result",
        ),
    )
    op.create_index(
        "ix_grc_proposals_assessment_created",
        "grc_proposals",
        ["org_id", "assessment_id", "created_at", "id"],
    )
    op.create_index("ix_grc_proposals_status_lease", "grc_proposals", ["status", "lease_until"])
    op.execute("""
        CREATE FUNCTION grc_guard_proposal_update() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF ROW(OLD.id, OLD.org_id, OLD.assessment_id, OLD.version_id,
                   OLD.control_id, OLD.requested_by, OLD.query, OLD.created_at)
                IS DISTINCT FROM
               ROW(NEW.id, NEW.org_id, NEW.assessment_id, NEW.version_id,
                   NEW.control_id, NEW.requested_by, NEW.query, NEW.created_at)
            THEN
                RAISE EXCEPTION 'GRC proposal request identity is immutable'
                    USING ERRCODE = '23514';
            END IF;
            IF OLD.status IN ('succeeded', 'failed', 'cancelled')
                AND OLD IS DISTINCT FROM NEW
            THEN
                RAISE EXCEPTION 'Terminal GRC proposals are immutable'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER grc_proposal_immutable_fields BEFORE UPDATE ON grc_proposals
        FOR EACH ROW EXECUTE FUNCTION grc_guard_proposal_update()
    """)


def downgrade() -> None:
    op.drop_table("grc_proposals")
    op.execute("DROP FUNCTION grc_guard_proposal_update()")
