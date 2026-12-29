"""Keep synthetic catalog drafts and publication approvals append-only.

Revision ID: 007_grc_catalog_drafts
Revises: 006_grc_advisory_merge
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "007_grc_catalog_drafts"
down_revision = "006_grc_advisory_merge"
branch_labels = None
depends_on = None


def _assessment_guard(tenant_scoped: bool) -> None:
    catalog = "JOIN grc_frameworks AS f ON f.id = v.framework_id" if tenant_scoped else ""
    tenancy = "AND (f.org_id IS NULL OR f.org_id = NEW.org_id)" if tenant_scoped else ""
    op.execute(f"""
        CREATE OR REPLACE FUNCTION grc_require_published_version()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM grc_framework_versions AS v {catalog}
                WHERE v.id = NEW.version_id AND v.published_at IS NOT NULL {tenancy}
            ) THEN
                RAISE EXCEPTION 'GRC assessments require an accessible published framework version'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)


def upgrade() -> None:
    op.add_column("grc_frameworks", sa.Column("org_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_grc_framework_org", "grc_frameworks", "organizations", ["org_id"], ["id"]
    )
    op.create_check_constraint(
        "ck_grc_org_framework_synthetic", "grc_frameworks", "org_id IS NULL OR synthetic"
    )
    op.drop_constraint("grc_frameworks_key_key", "grc_frameworks", type_="unique")
    op.create_index(
        "uq_grc_framework_public_key",
        "grc_frameworks",
        ["key"],
        unique=True,
        postgresql_where=sa.text("org_id IS NULL"),
    )
    op.create_index(
        "uq_grc_framework_org_key",
        "grc_frameworks",
        ["org_id", "key"],
        unique=True,
        postgresql_where=sa.text("org_id IS NOT NULL"),
    )
    _assessment_guard(tenant_scoped=True)

    op.create_table(
        "grc_catalog_drafts",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("org_id", sa.UUID(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("document", JSONB(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["org_id", "created_by"], ["users.org_id", "users.id"]),
        sa.UniqueConstraint("org_id", "id", name="uq_grc_catalog_draft_org_id"),
        sa.CheckConstraint("sha256 ~ '^[a-f0-9]{64}$'", name="ck_grc_catalog_sha256"),
    )
    op.create_index(
        "ix_grc_catalog_drafts_org_created", "grc_catalog_drafts", ["org_id", "created_at", "id"]
    )
    op.create_table(
        "grc_catalog_publications",
        sa.Column("draft_id", sa.UUID(), primary_key=True),
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column(
            "version_id",
            sa.UUID(),
            sa.ForeignKey("grc_framework_versions.id"),
            unique=True,
            nullable=False,
        ),
        sa.Column("published_by", sa.UUID(), nullable=False),
        sa.Column(
            "published_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "draft_id"], ["grc_catalog_drafts.org_id", "grc_catalog_drafts.id"]
        ),
        sa.ForeignKeyConstraint(["org_id", "published_by"], ["users.org_id", "users.id"]),
    )
    for table in ("grc_catalog_drafts", "grc_catalog_publications"):
        op.execute(f"""
            CREATE TRIGGER grc_append_only BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION grc_reject_change()
        """)
        op.execute(f"""
            CREATE TRIGGER grc_no_truncate BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION grc_reject_change()
        """)
    op.execute("""
        CREATE FUNCTION grc_guard_catalog_publication() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM grc_catalog_drafts AS d
                JOIN users AS u ON u.org_id = d.org_id AND u.id = NEW.published_by
                JOIN grc_framework_versions AS v ON v.id = NEW.version_id
                JOIN grc_frameworks AS f ON f.id = v.framework_id AND f.org_id = d.org_id
                WHERE d.org_id = NEW.org_id AND d.id = NEW.draft_id
                    AND d.created_by <> NEW.published_by AND u.role = 'owner' AND u.is_active
                    AND f.key = d.document ->> 'framework_key' AND v.version = d.document ->> 'version'
                    AND v.published_at IS NOT NULL
            ) THEN
                RAISE EXCEPTION 'GRC catalog publication requires an independent owner and its sealed version'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER grc_catalog_publication_guard BEFORE INSERT ON grc_catalog_publications
        FOR EACH ROW EXECUTE FUNCTION grc_guard_catalog_publication()
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM grc_catalog_drafts)
                OR EXISTS (SELECT 1 FROM grc_frameworks WHERE org_id IS NOT NULL)
            THEN
                RAISE EXCEPTION 'Downgrading would discard private GRC catalog data';
            END IF;
        END $$;
    """)
    op.drop_table("grc_catalog_publications")
    op.execute("DROP FUNCTION grc_guard_catalog_publication()")
    op.drop_table("grc_catalog_drafts")
    _assessment_guard(tenant_scoped=False)
    op.drop_index("uq_grc_framework_org_key", table_name="grc_frameworks")
    op.drop_index("uq_grc_framework_public_key", table_name="grc_frameworks")
    op.create_unique_constraint("grc_frameworks_key_key", "grc_frameworks", ["key"])
    op.drop_constraint("ck_grc_org_framework_synthetic", "grc_frameworks", type_="check")
    op.drop_constraint("fk_grc_framework_org", "grc_frameworks", type_="foreignkey")
    op.drop_column("grc_frameworks", "org_id")
