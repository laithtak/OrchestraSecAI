import gzip
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import pytest
import pytest_asyncio
from sqlalchemy import delete, update

from orchestrasecai.domain.advisory_feeds import (
    SOURCE_URLS,
    AdvisoryDownload,
    AdvisorySource,
    InvalidAdvisoryFeed,
    advisory_shard,
    parse_advisory_feed,
)
from orchestrasecai.domain.services.advisories import publish_snapshot, read_advisories
from orchestrasecai.persistence.tables.advisories import AdvisorySnapshot
from orchestrasecai.workers.tasks import advisories

from .test_vulnerability_imports import PATH, SCANNER, _target

pytestmark = pytest.mark.asyncio

CVE = "CVE-2026-12345"


@pytest_asyncio.fixture
async def advisory_db(db_factory):
    async with db_factory() as db:
        await db.execute(delete(AdvisorySnapshot))
        await db.commit()
    yield db_factory
    async with db_factory() as db:
        await db.execute(delete(AdvisorySnapshot))
        await db.commit()


def _fixtures(now: datetime) -> dict[AdvisorySource, AdvisoryDownload]:
    kev = json.dumps(
        {
            "catalogVersion": "2026.06.20",
            "dateReleased": (now - timedelta(hours=1)).isoformat(),
            "count": 1,
            "vulnerabilities": [{"cveID": CVE}],
        }
    ).encode()
    epss = gzip.compress(
        (
            "#model_version:v2026.06.15,score_date:"
            + (now - timedelta(hours=1)).isoformat()
            + f"\ncve,epss,percentile\n{CVE},0.8,0.95\n"
        ).encode()
    )
    return {
        source: AdvisoryDownload(
            SOURCE_URLS[source], now, sha256(raw).hexdigest(), parse_advisory_feed(source, raw)
        )
        for source, raw in ((AdvisorySource.cisa_kev, kev), (AdvisorySource.first_epss, epss))
    }


async def test_refresh_retains_last_known_good_and_exposes_freshness(
    api, advisory_db, tenant_a, tenant_b, monkeypatch
):
    client, _ = api
    target = await _target(advisory_db, tenant_a)
    uploaded = await client.post(
        f"{PATH}/targets/{target}",
        params={"source": SCANNER},
        json=[
            {"external_id": "A", "title": "Synthetic finding", "severity": "medium", "cve": CVE},
            {"external_id": "B", "title": "Other synthetic finding", "severity": "high"},
        ],
        headers=tenant_a.headers("analyst"),
    )
    assert uploaded.status_code == 201, uploaded.text
    path = f"{PATH}/{uploaded.json()['id']}/advisories"
    viewer = tenant_a.headers("viewer")
    empty = await client.get(path, headers=viewer)
    assert empty.status_code == 200, empty.text
    assert [source["freshness"] for source in empty.json()["sources"]] == [
        "unavailable",
        "unavailable",
    ]
    assert (await client.get(path, headers=tenant_b.headers())).status_code == 404

    now = datetime.now(UTC)
    downloads = _fixtures(now)
    monkeypatch.setattr(advisories, "async_session_factory", advisory_db)

    async def read_fixture(source):
        return downloads[source]

    monkeypatch.setattr(advisories, "fetch_advisory_feed", read_fixture)
    assert await advisories.refresh_public_advisories_task({}) == {
        "cisa_kev": "updated",
        "first_epss": "updated",
    }

    fresh = await client.get(path, headers=viewer)
    assert fresh.status_code == 200, fresh.text
    view = fresh.json()
    assert [source["freshness"] for source in view["sources"]] == ["fresh", "fresh"]
    assert view["sources"][0]["sha256"] == downloads[AdvisorySource.cisa_kev].sha256
    found, other = view["findings"]
    assert found["kev_listed"] is True
    assert found["epss_score"] == 0.8
    assert found["epss_percentile"] == 0.95
    assert found["next_action"] == "prioritize_remediation"
    assert other["next_action"] == "assess_with_local_context"

    kev = downloads[AdvisorySource.cisa_kev]
    downloads[AdvisorySource.cisa_kev] = replace(
        kev,
        fetched_at=now + timedelta(minutes=1),
        feed=replace(kev.feed, published_at=now - timedelta(days=2)),
    )

    async def broken_refresh(source):
        if source is AdvisorySource.first_epss:
            raise InvalidAdvisoryFeed("corrupt data")
        return downloads[source]

    monkeypatch.setattr(advisories, "fetch_advisory_feed", broken_refresh)
    assert await advisories.refresh_public_advisories_task({}) == {
        "cisa_kev": "retained",
        "first_epss": "failed",
    }
    assert (await client.get(path, headers=viewer)).json() == view

    async with advisory_db() as db:
        await db.execute(update(AdvisorySnapshot).values(fetched_at=now - timedelta(days=3)))
        await db.commit()
    stale = await client.get(path, headers=viewer, params={"limit": 1})
    assert [source["freshness"] for source in stale.json()["sources"]] == ["stale", "stale"]
    assert stale.json()["findings"][0]["epss_score"] == 0.8
    assert stale.json()["findings"][0]["next_action"] == "assess_with_local_context"


async def test_old_epss_publication_stays_stale_after_new_download(advisory_db):
    now = datetime.now(UTC)
    epss = _fixtures(now)[AdvisorySource.first_epss]
    delayed = replace(epss, feed=replace(epss.feed, published_at=now - timedelta(days=3)))
    async with advisory_db() as db:
        assert await publish_snapshot(db, AdvisorySource.first_epss, delayed)
        await db.commit()

    async with advisory_db() as db:
        result = await read_advisories(db, {CVE})
        assert result[AdvisorySource.first_epss].is_fresh(now) is False


async def test_advisory_lookup_only_transfers_requested_json_entries(advisory_db, monkeypatch):
    downloads = _fixtures(datetime.now(UTC))
    epss = downloads[AdvisorySource.first_epss]
    shard = advisory_shard(CVE)
    other = "CVE-2026-12601"
    assert advisory_shard(other) == shard
    entry = epss.feed.shards[shard][CVE]
    epss = replace(
        epss,
        feed=replace(
            epss.feed,
            shards={
                shard: {
                    CVE: entry,
                    other: {"score": 0.1, "percentile": 0.2},
                }
            },
            count=2,
        ),
    )
    async with advisory_db.begin() as db:
        await publish_snapshot(db, AdvisorySource.first_epss, epss)
        await publish_snapshot(db, AdvisorySource.cisa_kev, downloads[AdvisorySource.cisa_kev])

    async with advisory_db() as db:
        empty = await read_advisories(db, set())
        assert set(empty) == set(AdvisorySource)
        assert all(not match.entries for match in empty.values())

        execute = db.execute

        async def inspect_results(*args, **kwargs):
            result = (await execute(*args, **kwargs)).freeze()
            assert all(payload in ({}, entry, None) for _, _, payload in result.data)
            return result()

        monkeypatch.setattr(db, "execute", inspect_results)
        missing = "CVE-2026-12857"
        assert advisory_shard(missing) == shard
        matches = await read_advisories(db, {CVE, missing})
        assert matches[AdvisorySource.first_epss].entries == {CVE: entry}
        assert matches[AdvisorySource.cisa_kev].entries == {CVE: {}}
