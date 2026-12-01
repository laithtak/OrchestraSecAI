"""Add evidence artifact provenance and source-scoped text chunks."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "007_grc_artifacts"
down_revision = "006_grc_advisory_merge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_grc_revision_evidence_id",
        "grc_evidence_revisions",
        ["org_id", "assessment_id", "evidence_id", "id"],
    )
    op.create_table(
        "grc_artifacts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_revision_id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("filename", sa.String(180), nullable=False),
        sa.Column("media_type", sa.String(120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("classification", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("lease_token", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "evidence_id", "evidence_revision_id"],
            [
                "grc_evidence_revisions.org_id",
                "grc_evidence_revisions.assessment_id",
                "grc_evidence_revisions.evidence_id",
                "grc_evidence_revisions.id",
            ],
            name="fk_grc_artifact_evidence_revision",
        ),
        sa.UniqueConstraint("org_id", "assessment_id", "id", name="uq_grc_artifact_scope"),
        sa.CheckConstraint("size_bytes > 0", name="ck_grc_artifact_size"),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="ck_grc_artifact_sha256"),
        sa.CheckConstraint(
            "classification IN ('internal', 'confidential', 'restricted')",
            name="ck_grc_artifact_classification",
        ),
        sa.CheckConstraint(
            "status IN ('quarantined', 'processing', 'ready', 'rejected', 'failed')",
            name="ck_grc_artifact_status",
        ),
    )
    op.create_index("ix_grc_artifact_worker", "grc_artifacts", ["status", "created_at"])
    op.create_index(
        "ix_grc_artifact_evidence",
        "grc_artifacts",
        ["org_id", "assessment_id", "evidence_id", "created_at"],
    )
    op.create_table(
        "grc_artifact_chunks",
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("artifact_id", sa.Uuid(), primary_key=True),
        sa.Column("ordinal", sa.Integer(), primary_key=True),
        sa.Column("page", sa.Integer()),
        sa.Column("section", sa.String(120)),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "search",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('simple'::regconfig, content)", persisted=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "artifact_id"],
            ["grc_artifacts.org_id", "grc_artifacts.assessment_id", "grc_artifacts.id"],
            name="fk_grc_artifact_chunk_scope",
        ),
        sa.CheckConstraint("ordinal >= 0", name="ck_grc_artifact_chunk_ordinal"),
        sa.CheckConstraint(
            "char_length(content) BETWEEN 1 AND 2000", name="ck_grc_artifact_chunk_text"
        ),
    )
    op.create_index(
        "ix_grc_artifact_chunk_search", "grc_artifact_chunks", ["search"], postgresql_using="gin"
    )
    op.create_index(
        "ix_grc_artifact_chunk_scope", "grc_artifact_chunks", ["org_id", "assessment_id"]
    )
    op.execute("""
        CREATE FUNCTION grc_protect_artifact_provenance() RETURNS trigger LANGUAGE plpgsql AS $$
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
    op.execute("""
        CREATE TRIGGER grc_artifact_provenance
        BEFORE UPDATE OR DELETE ON grc_artifacts FOR EACH ROW
        EXECUTE FUNCTION grc_protect_artifact_provenance()
    """)
    op.execute("""
        CREATE TRIGGER grc_artifact_chunk_history
        BEFORE UPDATE OR DELETE ON grc_artifact_chunks FOR EACH ROW
        EXECUTE FUNCTION grc_reject_change()
    """)


def downgrade() -> None:
    # Export and reconcile stored objects before any downgrade in a deployed instance.
    op.drop_table("grc_artifact_chunks")
    op.drop_table("grc_artifacts")
    op.execute("DROP FUNCTION grc_protect_artifact_provenance()")
    op.drop_constraint("uq_grc_revision_evidence_id", "grc_evidence_revisions", type_="unique")
