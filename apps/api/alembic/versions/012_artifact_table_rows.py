"""Preserve reliable CSV row cells alongside searchable text.

Revision ID: 012_artifact_table_rows
Revises: 011_artifact_language
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "012_artifact_table_rows"
down_revision: str | None = "011_artifact_language"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("grc_artifact_chunks", sa.Column("table_cells", JSONB, nullable=True))
    op.create_check_constraint(
        "ck_grc_artifact_chunk_table_cells",
        "grc_artifact_chunks",
        "table_cells IS NULL OR (jsonb_typeof(table_cells) = 'array' "
        "AND jsonb_array_length(table_cells) BETWEEN 1 AND 200)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_grc_artifact_chunk_table_cells", "grc_artifact_chunks", type_="check")
    op.drop_column("grc_artifact_chunks", "table_cells")
