import gzip
import json

import httpx
import pytest

from orchestrasecai.domain import advisory_feeds
from orchestrasecai.domain.advisory_feeds import (
    SOURCE_URLS,
    AdvisorySource,
    InvalidAdvisoryFeed,
    advisory_shard,
    fetch_advisory_feed,
    parse_advisory_feed,
)

CVE = "CVE-2026-12345"
EPSS = (
    b"#model_version:v2026.06.15,score_date:2026-06-20T13:30:02Z\n"
    b"cve,epss,percentile\n"
    b"CVE-2026-12345,0.02010,0.70190\n"
)


def test_read_current_publisher_formats():
    kev = parse_advisory_feed(
        AdvisorySource.cisa_kev,
        json.dumps(
            {
                "catalogVersion": "2026.06.20",
                "dateReleased": "2026-06-20T15:10:00+00:00",
                "count": 1,
                "vulnerabilities": [{"cveID": CVE}],
            }
        ).encode(),
    )
    assert kev.shards[advisory_shard(CVE)] == {CVE: {}}
    epss = parse_advisory_feed(AdvisorySource.first_epss, gzip.compress(EPSS))
    assert epss.version == "v2026.06.15"
    assert epss.shards[advisory_shard(CVE)][CVE] == {"score": 0.0201, "percentile": 0.7019}


@pytest.mark.parametrize(
    "raw",
    [
        b"empty",
        EPSS.replace(b"0.02010", b"NaN"),
        EPSS.replace(b"0.70190", b"1.1"),
        EPSS + b"CVE-2026-12345,0,0\n",
        EPSS.splitlines(keepends=True)[0],
    ],
)
def test_rejects_invalid_scores_metadata_and_duplicates(raw):
    with pytest.raises(InvalidAdvisoryFeed):
        parse_advisory_feed(AdvisorySource.first_epss, gzip.compress(raw))


def test_bounded_gzip_expansion(monkeypatch):
    monkeypatch.setattr(advisory_feeds, "MAX_EXPANDED_BYTES", 256)
    with pytest.raises(InvalidAdvisoryFeed):
        parse_advisory_feed(AdvisorySource.first_epss, gzip.compress(b" " * 257))


async def _resolver(host: str, port: int) -> list[str]:
    assert host == "epss.empiricalsecurity.com"
    assert port == 443
    return ["93.184.216.34"]


@pytest.mark.asyncio
async def test_fetch_pins_host_and_accepts_single_relative_publisher_redirect():
    visited = []

    def response(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "93.184.216.34"
        assert request.headers["Host"] == "epss.empiricalsecurity.com"
        assert request.extensions["sni_hostname"] == "epss.empiricalsecurity.com"
        assert request.method == "GET"
        assert not request.url.query
        visited.append(request.url.path)
        if request.url.path.endswith("-current.csv.gz"):
            return httpx.Response(302, headers={"Location": "epss_scores-2026-06-20.csv.gz"})
        return httpx.Response(200, stream=httpx.ByteStream(gzip.compress(EPSS)))

    result = await fetch_advisory_feed(
        AdvisorySource.first_epss, inner=httpx.MockTransport(response), resolver=_resolver
    )
    assert result.url == SOURCE_URLS[AdvisorySource.first_epss].replace("current", "2026-06-20")
    assert len(visited) == 2
    assert result.feed.count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "location",
    [
        "https://epss.empiricalsecurity.com/epss_scores-2026-06-20.csv.gz",
        "//localhost/epss_scores-2026-06-20.csv.gz",
        "admin/config",
        "epss_scores-2026-06-20.csv.gz?include=asset",
    ],
)
async def test_rejects_unexpected_redirect_before_second_request(location):
    visited = []

    def redirect(request: httpx.Request) -> httpx.Response:
        visited.append(request.url)
        return httpx.Response(302, headers={"Location": location})

    with pytest.raises(InvalidAdvisoryFeed, match="redirect"):
        await fetch_advisory_feed(
            AdvisorySource.first_epss, inner=httpx.MockTransport(redirect), resolver=_resolver
        )
    assert len(visited) == 1


@pytest.mark.asyncio
async def test_rejects_transport_partial_content_even_for_well_formed_fixture():
    def partial_response(request: httpx.Request) -> httpx.Response:
        return httpx.Response(206, stream=httpx.ByteStream(gzip.compress(EPSS)))

    with pytest.raises(InvalidAdvisoryFeed, match="complete"):
        await fetch_advisory_feed(
            AdvisorySource.first_epss,
            inner=httpx.MockTransport(partial_response),
            resolver=_resolver,
        )
