from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, SmallInteger, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from orchestrasecai.persistence.base import Base


class AdvisorySnapshot(Base):
    __tablename__ = "advisory_snapshots"
    __table_args__ = (
        CheckConstraint("source IN ('cisa_kev', 'first_epss')", name="ck_advisory_snapshot_source"),
        CheckConstraint("entry_count > 0", name="ck_advisory_entry_count"),
    )

    source: Mapped[str] = mapped_column(String(16), primary_key=True)
    source_url: Mapped[str] = mapped_column(String(255))
    source_version: Mapped[str] = mapped_column(String(32))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sha256: Mapped[str] = mapped_column(String(64))
    entry_count: Mapped[int] = mapped_column(Integer)


class AdvisorySnapshotShard(Base):
    __tablename__ = "advisory_snapshot_shards"
    __table_args__ = (
        CheckConstraint("shard BETWEEN 0 AND 255", name="ck_advisory_snapshot_shard"),
    )

    source: Mapped[str] = mapped_column(
        ForeignKey("advisory_snapshots.source", ondelete="CASCADE"), primary_key=True
    )
    shard: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    entries: Mapped[dict] = mapped_column(JSONB)
