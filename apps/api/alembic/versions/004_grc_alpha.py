"""Persist the GRC catalog and tenant assessment workflow.

Revision ID: 004_grc_alpha
Revises: 003
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "004_grc_alpha"
down_revision: str | None = "003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APPEND_ONLY_TABLES = (
    "grc_frameworks",
    "grc_assessments",
    "grc_evidence",
    "grc_evidence_revisions",
    "grc_conclusions",
    "grc_evidence_mappings",
    "grc_reviews",
)


def upgrade() -> None:
    op.create_unique_constraint("uq_users_org_id_id", "users", ["org_id", "id"])
    op.create_table(
        "grc_frameworks",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("synthetic", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint(
            "key <> '' AND key !~ '^[[:space:]]|[[:space:]]$'", name="ck_grc_framework_key"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    op.create_table(
        "grc_framework_versions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("framework_id", sa.UUID(), nullable=False),
        sa.Column("version", sa.String(length=100), nullable=False),
        sa.Column("source", sa.String(length=500), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "version <> '' AND version !~ '^[[:space:]]|[[:space:]]$'",
            name="ck_grc_framework_version",
        ),
        sa.ForeignKeyConstraint(
            ["framework_id"],
            ["grc_frameworks.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("framework_id", "version", name="uq_grc_framework_version"),
    )
    op.create_table(
        "grc_assessments",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("version_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "created_by"], ["users.org_id", "users.id"], name="fk_grc_assessment_creator"
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["grc_framework_versions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "id", "version_id", name="uq_grc_assessment_org_version"),
        sa.UniqueConstraint("org_id", "id", name="uq_grc_assessment_org_id"),
    )
    op.create_index(
        "ix_grc_assessment_org_created",
        "grc_assessments",
        ["org_id", "created_at", "id"],
        unique=False,
    )
    op.create_table(
        "grc_controls",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("version_id", sa.UUID(), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "code <> '' AND code !~ '^[[:space:]]|[[:space:]]$'", name="ck_grc_control_code"
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["grc_framework_versions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "code", name="uq_grc_control_code"),
        sa.UniqueConstraint("version_id", "id", name="uq_grc_control_version_id"),
    )
    op.create_table(
        "grc_conclusions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("assessment_id", sa.UUID(), nullable=False),
        sa.Column("version_id", sa.UUID(), nullable=False),
        sa.Column("control_id", sa.UUID(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("rationale", sa.String(length=4000), nullable=False),
        sa.Column("submitted_by", sa.UUID(), nullable=False),
        sa.Column(
            "submitted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('compliant', 'partially_compliant', 'non_compliant', 'not_applicable')",
            name="ck_grc_conclusion_status",
        ),
        sa.CheckConstraint("length(btrim(rationale)) > 0", name="ck_grc_conclusion_rationale"),
        sa.CheckConstraint("revision > 0", name="ck_grc_conclusion_revision_positive"),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "version_id"],
            ["grc_assessments.org_id", "grc_assessments.id", "grc_assessments.version_id"],
            name="fk_grc_conclusion_assessment",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "submitted_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_conclusion_submitter",
        ),
        sa.ForeignKeyConstraint(
            ["version_id", "control_id"],
            ["grc_controls.version_id", "grc_controls.id"],
            name="fk_grc_conclusion_control",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "assessment_id", "control_id", "revision", name="uq_grc_conclusion_revision"
        ),
        sa.UniqueConstraint(
            "org_id", "assessment_id", "id", name="uq_grc_conclusion_assessment_id"
        ),
    )
    op.create_table(
        "grc_evidence",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("assessment_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id"],
            ["grc_assessments.org_id", "grc_assessments.id"],
            name="fk_grc_evidence_assessment",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "created_by"], ["users.org_id", "users.id"], name="fk_grc_evidence_creator"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "assessment_id", "id", name="uq_grc_evidence_assessment_id"),
    )
    op.create_table(
        "grc_remediations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("assessment_id", sa.UUID(), nullable=False),
        sa.Column("version_id", sa.UUID(), nullable=False),
        sa.Column("control_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="open", nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("status IN ('open', 'done')", name="ck_grc_remediation_status"),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "version_id"],
            ["grc_assessments.org_id", "grc_assessments.id", "grc_assessments.version_id"],
            name="fk_grc_remediation_assessment",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "created_by"],
            ["users.org_id", "users.id"],
            name="fk_grc_remediation_creator",
        ),
        sa.ForeignKeyConstraint(
            ["version_id", "control_id"],
            ["grc_controls.version_id", "grc_controls.id"],
            name="fk_grc_remediation_control",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_grc_remediation_assessment",
        "grc_remediations",
        ["org_id", "assessment_id", "id"],
        unique=False,
    )
    op.create_table(
        "grc_evidence_revisions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("assessment_id", sa.UUID(), nullable=False),
        sa.Column("evidence_id", sa.UUID(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=500), nullable=False),
        sa.Column("description", sa.String(length=4000), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column(
            "registered_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("expires_at > registered_at", name="ck_grc_evidence_expiry"),
        sa.CheckConstraint("revision > 0", name="ck_grc_evidence_revision_positive"),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "evidence_id"],
            ["grc_evidence.org_id", "grc_evidence.assessment_id", "grc_evidence.id"],
            name="fk_grc_revision_evidence",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "created_by"], ["users.org_id", "users.id"], name="fk_grc_revision_creator"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("evidence_id", "revision", name="uq_grc_evidence_revision"),
        sa.UniqueConstraint(
            "org_id", "assessment_id", "id", name="uq_grc_evidence_revision_assessment_id"
        ),
    )
    op.create_table(
        "grc_reviews",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("assessment_id", sa.UUID(), nullable=False),
        sa.Column("conclusion_id", sa.UUID(), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("rationale", sa.String(length=4000), nullable=False),
        sa.Column("reviewed_by", sa.UUID(), nullable=False),
        sa.Column(
            "reviewed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("decision IN ('approve', 'reject')", name="ck_grc_review_decision"),
        sa.CheckConstraint("length(btrim(rationale)) > 0", name="ck_grc_review_rationale"),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "conclusion_id"],
            ["grc_conclusions.org_id", "grc_conclusions.assessment_id", "grc_conclusions.id"],
            name="fk_grc_review_conclusion",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "reviewed_by"], ["users.org_id", "users.id"], name="fk_grc_review_reviewer"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("conclusion_id"),
    )
    op.create_table(
        "grc_evidence_mappings",
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("assessment_id", sa.UUID(), nullable=False),
        sa.Column("conclusion_id", sa.UUID(), nullable=False),
        sa.Column("evidence_revision_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "conclusion_id"],
            ["grc_conclusions.org_id", "grc_conclusions.assessment_id", "grc_conclusions.id"],
            name="fk_grc_mapping_conclusion",
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "evidence_revision_id"],
            [
                "grc_evidence_revisions.org_id",
                "grc_evidence_revisions.assessment_id",
                "grc_evidence_revisions.id",
            ],
            name="fk_grc_mapping_evidence",
        ),
        sa.PrimaryKeyConstraint("conclusion_id", "evidence_revision_id"),
    )
    _protect_history()
    _seed_demo_catalog()


def downgrade() -> None:
    op.drop_table("grc_evidence_mappings")
    op.drop_table("grc_reviews")
    op.drop_table("grc_evidence_revisions")
    op.drop_index("ix_grc_remediation_assessment", table_name="grc_remediations")
    op.drop_table("grc_remediations")
    op.drop_table("grc_evidence")
    op.drop_table("grc_conclusions")
    op.drop_table("grc_controls")
    op.drop_index("ix_grc_assessment_org_created", table_name="grc_assessments")
    op.drop_table("grc_assessments")
    op.drop_table("grc_framework_versions")
    op.drop_table("grc_frameworks")
    op.drop_constraint("uq_users_org_id_id", "users", type_="unique")
    for function in (
        "grc_reject_change",
        "grc_guard_framework_version",
        "grc_guard_control",
        "grc_require_published_version",
        "grc_guard_review",
        "grc_guard_evidence_mapping",
    ):
        op.execute(f"DROP FUNCTION {function}()")


def _protect_history() -> None:
    op.execute("""
        CREATE FUNCTION grc_reject_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% records are append-only', TG_TABLE_NAME USING ERRCODE = '23514';
        END;
        $$
    """)
    for table in APPEND_ONLY_TABLES:
        op.execute(f"""
            CREATE TRIGGER grc_append_only BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION grc_reject_change()
        """)
    for table in (*APPEND_ONLY_TABLES, "grc_framework_versions", "grc_controls"):
        op.execute(f"""
            CREATE TRIGGER grc_no_truncate BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION grc_reject_change()
        """)

    # A version begins as a draft. Its sole permitted update publishes the
    # inventory, after which the metadata and every control are immutable.
    op.execute("""
        CREATE FUNCTION grc_guard_framework_version() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.published_at IS NULL THEN
                    RETURN NEW;
                END IF;
            ELSIF TG_OP = 'UPDATE' THEN
                IF OLD.published_at IS NULL AND NEW.published_at IS NOT NULL
                    AND ROW(NEW.id, NEW.framework_id, NEW.version, NEW.source)
                        IS NOT DISTINCT FROM ROW(OLD.id, OLD.framework_id, OLD.version, OLD.source)
                    AND EXISTS (SELECT 1 FROM grc_controls WHERE version_id = OLD.id)
                THEN
                    RETURN NEW;
                END IF;
            END IF;
            RAISE EXCEPTION 'GRC versions require controls before publication and are immutable'
                USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER grc_protect_framework_version
        BEFORE INSERT OR UPDATE OR DELETE ON grc_framework_versions
        FOR EACH ROW EXECUTE FUNCTION grc_guard_framework_version()
    """)
    op.execute("""
        CREATE FUNCTION grc_guard_control() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            publication_time timestamptz;
        BEGIN
            IF TG_OP = 'INSERT' THEN
                SELECT published_at INTO publication_time FROM grc_framework_versions
                WHERE id = NEW.version_id FOR UPDATE;
                IF FOUND AND publication_time IS NULL THEN
                    RETURN NEW;
                END IF;
            END IF;
            RAISE EXCEPTION 'GRC controls may only be added to a draft version'
                USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER grc_protect_control BEFORE INSERT OR UPDATE OR DELETE ON grc_controls
        FOR EACH ROW EXECUTE FUNCTION grc_guard_control()
    """)
    op.execute("""
        CREATE FUNCTION grc_require_published_version() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM grc_framework_versions
                WHERE id = NEW.version_id AND published_at IS NOT NULL
            ) THEN
                RAISE EXCEPTION 'GRC assessments require a published framework version'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER grc_published_assessment_version BEFORE INSERT ON grc_assessments
        FOR EACH ROW EXECUTE FUNCTION grc_require_published_version()
    """)

    # Lock the conclusion on either insert so a mapping cannot be added
    # concurrently with or after the conclusion's review.
    op.execute("""
        CREATE FUNCTION grc_guard_review() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            submitter uuid;
        BEGIN
            SELECT submitted_by INTO submitter FROM grc_conclusions
            WHERE org_id = NEW.org_id AND assessment_id = NEW.assessment_id
                AND id = NEW.conclusion_id
            FOR UPDATE;
            IF submitter = NEW.reviewed_by THEN
                RAISE EXCEPTION 'GRC submitters cannot review their own conclusions'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER grc_review_separation BEFORE INSERT ON grc_reviews
        FOR EACH ROW EXECUTE FUNCTION grc_guard_review()
    """)
    op.execute("""
        CREATE FUNCTION grc_guard_evidence_mapping() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM 1 FROM grc_conclusions
            WHERE org_id = NEW.org_id AND assessment_id = NEW.assessment_id
                AND id = NEW.conclusion_id
            FOR UPDATE;
            IF EXISTS (
                SELECT 1 FROM grc_reviews WHERE org_id = NEW.org_id
                    AND assessment_id = NEW.assessment_id AND conclusion_id = NEW.conclusion_id
            ) THEN
                RAISE EXCEPTION 'GRC evidence mappings are frozen at review'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER grc_freeze_reviewed_evidence BEFORE INSERT ON grc_evidence_mappings
        FOR EACH ROW EXECUTE FUNCTION grc_guard_evidence_mapping()
    """)


def _seed_demo_catalog() -> None:
    op.execute("""
        INSERT INTO grc_frameworks (id, key, name, synthetic)
        VALUES ('6ffb6a88-35e9-4a51-a293-aee6b33ed723', 'demo-grc',
                'Synthetic GRC Demonstration', true)
    """)
    op.execute("""
        INSERT INTO grc_framework_versions (id, framework_id, version, source)
        VALUES ('8ecfcd45-d2cf-4f9b-8efa-5c40ad8e1277',
                '6ffb6a88-35e9-4a51-a293-aee6b33ed723', '1',
                'OrchestraSecAI synthetic demonstration catalog')
    """)
    op.execute("""
        INSERT INTO grc_controls (id, version_id, code, title, description) VALUES
          ('81ba5969-ca2a-4d72-8a31-07e3adfae366', '8ecfcd45-d2cf-4f9b-8efa-5c40ad8e1277',
           'DEMO-01', 'Access review', 'Record a periodic review of active accounts.'),
          ('f2c38f78-cdc8-494b-acc8-82bc46ac08a6', '8ecfcd45-d2cf-4f9b-8efa-5c40ad8e1277',
           'DEMO-02', 'Backup recovery', 'Record a test restoration from backup.'),
          ('8abc1578-a457-47de-af6b-e2f5a2408cd0', '8ecfcd45-d2cf-4f9b-8efa-5c40ad8e1277',
           'DEMO-03', 'Audit log review', 'Document a review of administrative audit events.')
    """)
    op.execute("""
        UPDATE grc_framework_versions SET published_at = now()
        WHERE id = '8ecfcd45-d2cf-4f9b-8efa-5c40ad8e1277'
    """)
