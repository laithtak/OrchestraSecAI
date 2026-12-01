"""Evidence artifact provenance, processing state, and traceable text chunks."""

from datetime import datetime
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from orchestrasecai.persistence.base import Base


class GrcArtifact(Base):
    __tablename__ = "grc_artifacts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "evidence_id", "evidence_revision_id"],
            [
                "grc_evidence_revisions.org_id",
                "grc_evidence_revisions.assessment_id",
                "grc_evidence_revisions.evidence_id",
                "grc_evidence_revisions.id",
            ],
            name="fk_grc_artifact_evidence_revision",
        ),
        UniqueConstraint("org_id", "assessment_id", "id", name="uq_grc_artifact_scope"),
        CheckConstraint("size_bytes > 0", name="ck_grc_artifact_size"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="ck_grc_artifact_sha256"),
        CheckConstraint(
            "classification IN ('internal', 'confidential', 'restricted')",
            name="ck_grc_artifact_classification",
        ),
        CheckConstraint(
            "status IN ('quarantined', 'processing', 'ready', 'rejected', 'failed', 'purging', 'purged')",
            name="ck_grc_artifact_status",
        ),
        Index("ix_grc_artifact_worker", "status", "created_at"),
        Index("ix_grc_artifact_evidence", "org_id", "assessment_id", "evidence_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    evidence_id: Mapped[UUID]
    evidence_revision_id: Mapped[UUID] = mapped_column(unique=True)
    filename: Mapped[str] = mapped_column(String(180))
    media_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    classification: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    attempts: Mapped[int]
    lease_token: Mapped[UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    purge_after: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purge_lease_token: Mapped[UUID | None]
    purge_lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def storage_key(self) -> str:
        return f"grc/{self.org_id}/{self.assessment_id}/{self.id}/payload"


class GrcArtifactUploadIntent(Base):
    """Durable reference to an object whose artifact transaction has not committed."""

    __tablename__ = "grc_artifact_upload_intents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "assessment_id"],
            ["grc_assessments.org_id", "grc_assessments.id"],
        ),
        Index("ix_grc_upload_intent_cleanup", "created_at", "lease_until"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    assessment_id: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    lease_token: Mapped[UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def storage_key(self) -> str:
        return f"grc/{self.org_id}/{self.assessment_id}/{self.id}/payload"


class GrcArtifactChunk(Base):
    __tablename__ = "grc_artifact_chunks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id", "assessment_id", "artifact_id"],
            ["grc_artifacts.org_id", "grc_artifacts.assessment_id", "grc_artifacts.id"],
            name="fk_grc_artifact_chunk_scope",
        ),
        CheckConstraint("ordinal >= 0", name="ck_grc_artifact_chunk_ordinal"),
        CheckConstraint(
            "language IN ('en', 'ar', 'unknown')", name="ck_grc_artifact_chunk_language"
        ),
        CheckConstraint(
            "language_confidence BETWEEN 0 AND 1",
            name="ck_grc_artifact_chunk_language_confidence",
        ),
        CheckConstraint(
            "table_cells IS NULL OR (jsonb_typeof(table_cells) = 'array' "
            "AND jsonb_array_length(table_cells) BETWEEN 1 AND 200)",
            name="ck_grc_artifact_chunk_table_cells",
        ),
        CheckConstraint(
            "char_length(content) BETWEEN 1 AND 2000", name="ck_grc_artifact_chunk_text"
        ),
        Index("ix_grc_artifact_chunk_search", "search", postgresql_using="gin"),
        Index("ix_grc_artifact_chunk_scope", "org_id", "assessment_id"),
        UniqueConstraint(
            "org_id",
            "assessment_id",
            "artifact_id",
            "ordinal",
            name="uq_grc_artifact_chunk_tenant_scope",
        ),
    )

    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    artifact_id: Mapped[UUID] = mapped_column(primary_key=True)
    ordinal: Mapped[int] = mapped_column(primary_key=True)
    page: Mapped[int | None]
    section: Mapped[str | None] = mapped_column(String(120))
    content: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(8), server_default="unknown")
    language_confidence: Mapped[float] = mapped_column(Numeric(4, 3), server_default="0")
    table_cells: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    search: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('simple'::regconfig, content)", persisted=True)
    )


class GrcArtifactEmbedding(Base):
    """Optional vector representation of a reviewed artifact chunk."""

    __tablename__ = "grc_artifact_embeddings"
    __table_args__ = (
        ForeignKeyConstraint(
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
        CheckConstraint("model_id <> ''", name="ck_grc_embedding_model"),
        Index(
            "ix_grc_embedding_cosine",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_grc_embedding_scope", "org_id", "assessment_id", "model_id"),
    )

    artifact_id: Mapped[UUID] = mapped_column(primary_key=True)
    ordinal: Mapped[int] = mapped_column(primary_key=True)
    model_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    org_id: Mapped[UUID]
    assessment_id: Mapped[UUID]
    embedding: Mapped[list[float]] = mapped_column(Vector(384))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
