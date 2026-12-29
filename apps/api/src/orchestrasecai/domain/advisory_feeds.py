"""Bounded parsers and fixed transport policy for public remediation feeds."""

import asyncio
import csv
import gzip
import io
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from functools import partial
from hashlib import sha256
from zlib import error as ZlibError

import httpx

from orchestrasecai.domain.vulnerability_import import CVE_PATTERN
from orchestrasecai.security.egress import EgressPolicy, RequestBudget, guarded_client
from orchestrasecai.security.scope import TargetScope

MAX_DOWNLOAD_BYTES = 12 * 1024 * 1024
MAX_EXPANDED_BYTES = 40 * 1024 * 1024
MAX_FEED_ROWS = 600_000
KEV_MAX_ROWS = 10_000
SHARD_COUNT = 256
EPSS_REDIRECT = re.compile(r"/?epss_scores-[0-9]{4}-[0-9]{2}-[0-9]{2}\.csv\.gz")
EPSS_METADATA = re.compile(r"#model_version:([a-zA-Z0-9_.-]{1,32}),score_date:([^,\r\n]+)")


class AdvisorySource(StrEnum):
    cisa_kev = "cisa_kev"
    first_epss = "first_epss"


SOURCE_URLS = {
    AdvisorySource.cisa_kev: (
        "https://raw.githubusercontent.com/cisagov/kev-data/develop/"
        "known_exploited_vulnerabilities.json"
    ),
    AdvisorySource.first_epss: ("https://epss.empiricalsecurity.com/epss_scores-current.csv.gz"),
}

AdvisoryEntry = dict[str, float]


@dataclass(frozen=True)
class AdvisoryFeed:
    version: str
    published_at: datetime
    shards: dict[int, dict[str, AdvisoryEntry]]
    count: int


@dataclass(frozen=True)
class AdvisoryDownload:
    url: str
    fetched_at: datetime
    sha256: str
    feed: AdvisoryFeed


class InvalidAdvisoryFeed(ValueError):
    pass


def advisory_shard(cve: str) -> int:
    return int(cve.rsplit("-", 1)[-1]) % SHARD_COUNT


def _timestamp(value: str) -> datetime:
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        raise ValueError("Expected a source publication time with timezone")
    return timestamp.astimezone(UTC)


def _insert_entry(
    shards: dict[int, dict[str, AdvisoryEntry]], cve: str, entry: AdvisoryEntry
) -> None:
    if not isinstance(cve, str) or len(cve) > 32 or not CVE_PATTERN.fullmatch(cve):
        raise ValueError("Invalid CVE identifier")
    shard = shards.setdefault(advisory_shard(cve), {})
    if cve in shard:
        raise ValueError("Duplicate CVE identifier")
    shard[cve] = entry


def _parse_kev(body: bytes | bytearray) -> AdvisoryFeed:
    data = json.loads(body)
    version = data["catalogVersion"]
    published_at = _timestamp(data["dateReleased"])
    rows = data["vulnerabilities"]
    if (
        not isinstance(version, str)
        or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,32}", version)
        or not isinstance(rows, list)
        or type(data["count"]) is not int
        or len(rows) != data["count"]
        or not 0 < len(rows) <= KEV_MAX_ROWS
    ):
        raise ValueError("Invalid catalog metadata")
    shards: dict[int, dict[str, AdvisoryEntry]] = {}
    for row in rows:
        _insert_entry(shards, row["cveID"], {})
    return AdvisoryFeed(version, published_at, shards, len(rows))


def _parse_epss(body: bytes | bytearray) -> AdvisoryFeed:
    # Limiting the read protects memory even when the compressed input is very small.
    with gzip.GzipFile(fileobj=io.BytesIO(body)) as compressed:
        expanded = compressed.read(MAX_EXPANDED_BYTES + 1)
    if len(expanded) > MAX_EXPANDED_BYTES:
        raise ValueError("Expanded feed exceeds the byte limit")
    text = io.TextIOWrapper(io.BytesIO(expanded), encoding="utf-8-sig", newline="")
    metadata = EPSS_METADATA.fullmatch(text.readline().strip())
    if metadata is None:
        raise ValueError("Invalid EPSS metadata")
    version, published = metadata.groups()
    published_at = _timestamp(published)
    reader = csv.reader(text, strict=True)
    if next(reader, None) != ["cve", "epss", "percentile"]:
        raise ValueError("Invalid EPSS header")
    shards: dict[int, dict[str, AdvisoryEntry]] = {}
    count = 0
    for count, (cve, raw_score, raw_percentile) in enumerate(reader, 1):
        if count > MAX_FEED_ROWS:
            raise ValueError("EPSS exceeds the record limit")
        score, percentile = float(raw_score), float(raw_percentile)
        if not (0 <= score <= 1 and 0 <= percentile <= 1):
            raise ValueError("EPSS values must be between zero and one")
        _insert_entry(shards, cve, {"score": score, "percentile": percentile})
    if not count:
        raise ValueError("EPSS feed has no entries")
    return AdvisoryFeed(version, published_at, shards, count)


def parse_advisory_feed(source: AdvisorySource, body: bytes | bytearray) -> AdvisoryFeed:
    if len(body) > MAX_DOWNLOAD_BYTES:
        raise InvalidAdvisoryFeed("Public advisory download exceeds its byte limit")
    try:
        return _parse_kev(body) if source is AdvisorySource.cisa_kev else _parse_epss(body)
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OSError,
        EOFError,
        RecursionError,
        csv.Error,
        ZlibError,
    ):
        raise InvalidAdvisoryFeed(f"Invalid {source.value} advisory feed") from None


async def _download(
    client: httpx.AsyncClient, source: AdvisorySource, initial_url: str
) -> tuple[httpx.URL, bytearray]:
    url = httpx.URL(initial_url)
    for hop in range(2):
        async with client.stream("GET", url) as response:
            if response.is_redirect:
                location = response.headers.get("Location", "")
                if (
                    source is not AdvisorySource.first_epss
                    or hop
                    or not EPSS_REDIRECT.fullmatch(location)
                ):
                    raise InvalidAdvisoryFeed("Unexpected public advisory redirect")
                url = url.join(location)
                continue
            response.raise_for_status()
            if response.status_code != 200:
                raise InvalidAdvisoryFeed("Expected a complete public advisory download")
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise InvalidAdvisoryFeed("Unexpected HTTP compression on advisory response")
            body = bytearray()
            async for chunk in response.aiter_raw():
                if len(body) + len(chunk) > MAX_DOWNLOAD_BYTES:
                    raise InvalidAdvisoryFeed("Public advisory download exceeds its byte limit")
                body.extend(chunk)
            return url, body
    raise InvalidAdvisoryFeed("Too many public advisory redirects")


async def fetch_advisory_feed(
    source: AdvisorySource,
    *,
    inner: httpx.AsyncBaseTransport | None = None,
    resolver=None,
) -> AdvisoryDownload:
    url = SOURCE_URLS[source]
    host = httpx.URL(url).host
    scope = TargetScope(url, host, frozenset({host}), frozenset({443}), frozenset({"https"}))
    policy = EgressPolicy(scope, max_response_bytes=MAX_DOWNLOAD_BYTES + 1)
    async with asyncio.timeout(25):
        async with guarded_client(
            policy,
            user_agent="OrchestraSecAI Advisory Refresh",
            budget=RequestBudget(2),
            follow_redirects=False,
            inner=inner,
            resolver=resolver,
        ) as client:
            final_url, body = await _download(client, source, url)
    fetched_at = datetime.now(UTC)
    feed = await asyncio.to_thread(partial(parse_advisory_feed, source, body))
    if feed.published_at > fetched_at:
        raise InvalidAdvisoryFeed("Feed publication time is in the future")
    return AdvisoryDownload(str(final_url), fetched_at, sha256(body).hexdigest(), feed)
