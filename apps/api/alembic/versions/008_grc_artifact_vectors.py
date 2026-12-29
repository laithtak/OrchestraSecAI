"""Optional pgvector embeddings for tenant-scoped artifact retrieval.

Revision ID: 008_grc_artifact_vectors
Revises: 007_grc_artifacts
"""

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

from alembic import op

revision = "008_grc_artifact_vectors"
down_revision = "007_grc_artifacts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Production database provisioning must allow this extension before migration.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_unique_constraint(
        "uq_grc_artifact_chunk_tenant_scope",
        "grc_artifact_chunks",
        ["org_id", "assessment_id", "artifact_id", "ordinal"],
    )
    op.create_table(
        "grc_artifact_embeddings",
        sa.Column("artifact_id", sa.Uuid(), primary_key=True),
        sa.Column("ordinal", sa.Integer(), primary_key=True),
        sa.Column("model_id", sa.String(80), primary_key=True),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("embedding", Vector(384), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["org_id", "assessment_id", "artifact_id", "ordinal"],
            [
                "grc_artifact_chunks.org_id",
                "grc_artifact_chunks.assessment_id",
                "grc_artifact_chunks.artifact_id",
                "grc_artifact_chunks.ordinal",
            ],
            name="fk_grc_embedding_chunk_scope",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("model_id <> ''", name="ck_grc_embedding_model"),
    )
    op.create_index(
        "ix_grc_embedding_scope",
        "grc_artifact_embeddings",
        ["org_id", "assessment_id", "model_id"],
    )
    op.create_index(
        "ix_grc_embedding_cosine",
        "grc_artifact_embeddings",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_table("grc_artifact_embeddings")
    op.drop_constraint("uq_grc_artifact_chunk_tenant_scope", "grc_artifact_chunks", type_="unique")
    # The vector extension may be used by other features and is left installed.
