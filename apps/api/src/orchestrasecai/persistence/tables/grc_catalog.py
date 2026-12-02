"""Append-only governance records for synthetic catalog versions."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from orchestrasecai.persistence.base import Base


class GrcCatalogDraft(Base):
    __tablename__ = "grc_catalog_drafts"
    __table_args__ = (
        ForeignKeyConstraint(["org_id", "created_by"], ["users.org_id", "users.id"]),
        UniqueConstraint("org_id", "id", name="uq_grc_catalog_draft_org_id"),
        CheckConstraint("sha256 ~ '^[a-f0-9]{64}$'", name="ck_grc_catalog_sha256"),
        Index("ix_grc_catalog_drafts_org_created", "org_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    document: Mapped[dict] = mapped_column(JSONB)
    sha256: Mapped[str] = mapped_column(String(64))
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GrcCatalogPublication(Base):
    __tablename__ = "grc_catalog_publications"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "draft_id"], ["grc_catalog_drafts.org_id", "grc_catalog_drafts.id"]
        ),
        ForeignKeyConstraint(["org_id", "published_by"], ["users.org_id", "users.id"]),
    )

    draft_id: Mapped[UUID] = mapped_column(primary_key=True)
    org_id: Mapped[UUID]
    version_id: Mapped[UUID] = mapped_column(ForeignKey("grc_framework_versions.id"), unique=True)
    published_by: Mapped[UUID]
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
