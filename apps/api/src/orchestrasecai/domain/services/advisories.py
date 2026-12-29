from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import SmallInteger, String, and_, column, delete, select, true, values
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from orchestrasecai.domain.advisory_feeds import (
    AdvisoryDownload,
    AdvisoryEntry,
    AdvisorySource,
    advisory_shard,
)
from orchestrasecai.persistence.tables.advisories import AdvisorySnapshot, AdvisorySnapshotShard

MAX_REFRESH_AGE = timedelta(hours=48)
MAX_EPSS_PUBLICATION_AGE = timedelta(hours=48)


@dataclass
class AdvisoryMatches:
    snapshot: AdvisorySnapshot
    entries: dict[str, AdvisoryEntry] = field(default_factory=dict)

    def is_fresh(self, now: datetime) -> bool:
        if now - self.snapshot.fetched_at >= MAX_REFRESH_AGE:
            return False
        if self.snapshot.source == AdvisorySource.first_epss:
            return now - self.snapshot.published_at < MAX_EPSS_PUBLICATION_AGE
        return True


async def publish_snapshot(
    db: AsyncSession, source: AdvisorySource, download: AdvisoryDownload
) -> bool:
    feed = download.feed
    values = {
        "source_url": download.url,
        "source_version": feed.version,
        "published_at": feed.published_at,
        "fetched_at": download.fetched_at,
        "sha256": download.sha256,
        "entry_count": feed.count,
    }
    statement = insert(AdvisorySnapshot).values(source=source.value, **values)
    updated = await db.scalar(
        statement.on_conflict_do_update(
            index_elements=[AdvisorySnapshot.source],
            set_=values,
            where=and_(
                AdvisorySnapshot.published_at <= statement.excluded.published_at,
                AdvisorySnapshot.fetched_at < statement.excluded.fetched_at,
            ),
        ).returning(AdvisorySnapshot.source)
    )
    if updated is None:
        return False

    # The upsert serializes refreshes for this source. All shards are published together.
    shards = insert(AdvisorySnapshotShard).values(
        [
            {"source": source.value, "shard": shard, "entries": entries}
            for shard, entries in feed.shards.items()
        ]
    )
    await db.execute(
        shards.on_conflict_do_update(
            index_elements=[AdvisorySnapshotShard.source, AdvisorySnapshotShard.shard],
            set_={"entries": shards.excluded.entries},
        )
    )
    await db.execute(
        delete(AdvisorySnapshotShard).where(
            AdvisorySnapshotShard.source == source.value,
            AdvisorySnapshotShard.shard.not_in(feed.shards),
        )
    )
    return True


async def read_advisories(
    db: AsyncSession, cves: set[str]
) -> dict[AdvisorySource, AdvisoryMatches]:
    if not cves:
        snapshots = await db.scalars(select(AdvisorySnapshot))
        return {
            AdvisorySource(snapshot.source): AdvisoryMatches(snapshot) for snapshot in snapshots
        }

    # Query the requested JSON values without transferring complete shards.
    wanted = values(
        column("cve", String), column("shard", SmallInteger), name="wanted_advisories"
    ).data([(cve, advisory_shard(cve)) for cve in sorted(cves)])
    rows = await db.execute(
        select(AdvisorySnapshot, wanted.c.cve, AdvisorySnapshotShard.entries[wanted.c.cve])
        .select_from(AdvisorySnapshot)
        .join(wanted, true())
        .outerjoin(
            AdvisorySnapshotShard,
            and_(
                AdvisorySnapshotShard.source == AdvisorySnapshot.source,
                AdvisorySnapshotShard.shard == wanted.c.shard,
            ),
        )
    )
    result: dict[AdvisorySource, AdvisoryMatches] = {}
    for snapshot, cve, entry in rows:
        source = AdvisorySource(snapshot.source)
        matches = result.setdefault(source, AdvisoryMatches(snapshot))
        if entry is not None:
            matches.entries[cve] = entry
    return result
