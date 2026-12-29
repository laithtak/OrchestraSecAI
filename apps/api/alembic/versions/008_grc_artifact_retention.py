"""Freeze artifact retention and make incomplete object uploads recoverable."""

import sqlalchemy as sa

from alembic import op

revision = "008_grc_artifact_retention"
down_revision = "007_grc_artifacts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_grc_artifact_status", "grc_artifacts", type_="check")
    op.create_check_constraint(
        "ck_grc_artifact_status",
        "grc_artifacts",
        "status IN ('quarantined', 'processing', 'ready', 'rejected', 'failed', 'purging', 'purged')",
    )
    op.add_column("grc_artifacts", sa.Column("purge_after", sa.DateTime(timezone=True)))
    op.add_column("grc_artifacts", sa.Column("purged_at", sa.DateTime(timezone=True)))
    op.add_column("grc_artifacts", sa.Column("purge_lease_token", sa.Uuid()))
    op.add_column("grc_artifacts", sa.Column("purge_lease_until", sa.DateTime(timezone=True)))
    # Existing rows (if an operator has already used PR #14) receive the documented
    # default retention window. New rows freeze the configured window at upload.
    op.execute("""
        UPDATE grc_artifacts AS a
        SET purge_after = GREATEST(a.created_at + interval '365 days', r.expires_at)
        FROM grc_evidence_revisions AS r WHERE r.id = a.evidence_revision_id
    """)
    op.alter_column("grc_artifacts", "purge_after", nullable=False)
    op.execute("""
        CREATE OR REPLACE FUNCTION grc_protect_artifact_provenance()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'UPDATE' AND
                ROW(NEW.id, NEW.org_id, NEW.assessment_id, NEW.evidence_id,
                    NEW.evidence_revision_id, NEW.filename, NEW.media_type,
                    NEW.size_bytes, NEW.sha256, NEW.classification, NEW.created_at,
                    NEW.purge_after)
                IS NOT DISTINCT FROM
                ROW(OLD.id, OLD.org_id, OLD.assessment_id, OLD.evidence_id,
                    OLD.evidence_revision_id, OLD.filename, OLD.media_type,
                    OLD.size_bytes, OLD.sha256, OLD.classification, OLD.created_at,
                    OLD.purge_after)
            THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'Evidence artifact provenance is immutable' USING ERRCODE = '23514';
        END;
        $$
    """)
    op.create_index("ix_grc_artifact_retention", "grc_artifacts", ["purge_after", "purged_at"])
    op.execute("DROP TRIGGER grc_artifact_chunk_history ON grc_artifact_chunks")
    op.execute("""
        CREATE FUNCTION grc_guard_artifact_chunk_retention() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' AND EXISTS (
                SELECT 1 FROM grc_artifacts AS a
                JOIN grc_evidence_revisions AS r ON r.id = a.evidence_revision_id
                WHERE a.id = OLD.artifact_id AND a.org_id = OLD.org_id
                  AND a.assessment_id = OLD.assessment_id
                  AND a.status = 'purging'
                  AND a.purge_lease_token IS NOT NULL
                  AND a.purge_after <= now() AND r.expires_at <= now()
            ) THEN
                RETURN OLD;
            END IF;
            RAISE EXCEPTION 'Evidence chunks are immutable until retention purge'
                USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER grc_artifact_chunk_history
        BEFORE UPDATE OR DELETE ON grc_artifact_chunks FOR EACH ROW
        EXECUTE FUNCTION grc_guard_artifact_chunk_retention()
    """)
    op.create_table(
        "grc_artifact_upload_intents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("lease_token", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id"], ["grc_assessments.org_id", "grc_assessments.id"]
        ),
    )
    op.create_index(
        "ix_grc_upload_intent_cleanup",
        "grc_artifact_upload_intents",
        ["created_at", "lease_until"],
    )


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM grc_artifact_upload_intents)
             OR EXISTS (SELECT 1 FROM grc_artifacts WHERE purged_at IS NOT NULL)
          THEN
            RAISE EXCEPTION 'Downgrade would discard artifact retention history';
          END IF;
        END $$;
    """)
    op.drop_index("ix_grc_upload_intent_cleanup", table_name="grc_artifact_upload_intents")
    op.drop_table("grc_artifact_upload_intents")
    op.execute("DROP TRIGGER grc_artifact_chunk_history ON grc_artifact_chunks")
    op.execute("DROP FUNCTION grc_guard_artifact_chunk_retention()")
    op.execute("""
        CREATE TRIGGER grc_artifact_chunk_history
        BEFORE UPDATE OR DELETE ON grc_artifact_chunks FOR EACH ROW
        EXECUTE FUNCTION grc_reject_change()
    """)
    op.drop_index("ix_grc_artifact_retention", table_name="grc_artifacts")
    op.drop_constraint("ck_grc_artifact_status", "grc_artifacts", type_="check")
    op.create_check_constraint(
        "ck_grc_artifact_status",
        "grc_artifacts",
        "status IN ('quarantined', 'processing', 'ready', 'rejected', 'failed')",
    )
    for column in ("purge_lease_until", "purge_lease_token", "purged_at", "purge_after"):
        op.drop_column("grc_artifacts", column)
    op.execute("""
        CREATE OR REPLACE FUNCTION grc_protect_artifact_provenance()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'UPDATE' AND
                ROW(NEW.id, NEW.org_id, NEW.assessment_id, NEW.evidence_id,
                    NEW.evidence_revision_id, NEW.filename, NEW.media_type,
                    NEW.size_bytes, NEW.sha256, NEW.classification, NEW.created_at)
                IS NOT DISTINCT FROM
                ROW(OLD.id, OLD.org_id, OLD.assessment_id, OLD.evidence_id,
                    OLD.evidence_revision_id, OLD.filename, OLD.media_type,
                    OLD.size_bytes, OLD.sha256, OLD.classification, OLD.created_at)
            THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'Evidence artifact provenance is immutable' USING ERRCODE = '23514';
        END;
        $$
    """)
