import httpx

from orchestrasecai.domain.advisory_feeds import (
    AdvisorySource,
    InvalidAdvisoryFeed,
    fetch_advisory_feed,
)
from orchestrasecai.domain.services.advisories import publish_snapshot
from orchestrasecai.observability.logging import get_logger
from orchestrasecai.persistence.session import async_session_factory
from orchestrasecai.security.ssrf import SSRFError

logger = get_logger(__name__)


async def refresh_public_advisories_task(ctx) -> dict[str, str]:
    results = {}
    for source in AdvisorySource:
        try:
            download = await fetch_advisory_feed(source)
        except (InvalidAdvisoryFeed, httpx.HTTPError, SSRFError, TimeoutError) as exc:
            logger.warning(
                "advisory_refresh_failed", source=source.value, reason=type(exc).__name__
            )
            results[source.value] = "failed"
            continue
        async with async_session_factory() as db:
            updated = await publish_snapshot(db, source, download)
            await db.commit()
        results[source.value] = "updated" if updated else "retained"
    logger.info("advisory_refresh_finished", results=results)
    return results
