"""Record conservative language hints for evidence chunks.

Revision ID: 011_artifact_language
Revises: 010_vulnerability_triage
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "011_artifact_language"
down_revision: str | None = "010_vulnerability_triage"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "grc_artifact_chunks",
        sa.Column("language", sa.String(8), nullable=False, server_default="unknown"),
    )
    op.add_column(
        "grc_artifact_chunks",
        sa.Column("language_confidence", sa.Numeric(4, 3), nullable=False, server_default="0"),
    )
    op.create_check_constraint(
        "ck_grc_artifact_chunk_language",
        "grc_artifact_chunks",
        "language IN ('en', 'ar', 'unknown')",
    )
    op.create_check_constraint(
        "ck_grc_artifact_chunk_language_confidence",
        "grc_artifact_chunks",
        "language_confidence BETWEEN 0 AND 1",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_grc_artifact_chunk_language_confidence", "grc_artifact_chunks", type_="check"
    )
    op.drop_constraint("ck_grc_artifact_chunk_language", "grc_artifact_chunks", type_="check")
    op.drop_column("grc_artifact_chunks", "language_confidence")
    op.drop_column("grc_artifact_chunks", "language")
