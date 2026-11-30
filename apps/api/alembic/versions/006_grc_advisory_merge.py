"""Join the Alpha import integration and advisory migration branches.

Revision ID: 006_grc_advisory_merge
Revises: 005_grc_vulnerability_imports, 005_vulnerability_advisories
"""

from collections.abc import Sequence

revision: str = "006_grc_advisory_merge"
down_revision: tuple[str, str] = ("005_grc_vulnerability_imports", "005_vulnerability_advisories")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
