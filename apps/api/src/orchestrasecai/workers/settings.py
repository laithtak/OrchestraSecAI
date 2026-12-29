from datetime import UTC

from arq import cron, func
from arq.connections import RedisSettings

from orchestrasecai.config import get_settings
from orchestrasecai.observability.logging import configure_logging, get_logger
from orchestrasecai.observability.sentry import init_sentry
from orchestrasecai.observability.tracing import init_tracing
from orchestrasecai.workers.tasks.advisories import refresh_public_advisories_task
from orchestrasecai.workers.tasks.ai import run_ai_analysis_task
from orchestrasecai.workers.tasks.grc_artifacts import (
    embed_grc_artifact_task,
    process_grc_artifact_task,
    purge_grc_artifact_task,
    reconcile_grc_upload_intent_task,
)
from orchestrasecai.workers.tasks.grc_proposals import (
    reconcile_grc_proposal_jobs_task,
    run_grc_proposal_task,
)
from orchestrasecai.workers.tasks.scan import reap_stale_scans_task, run_agent_scan_task

settings = get_settings()
logger = get_logger(__name__)


async def on_startup(ctx):
    configure_logging(settings.otel_service_name_worker)
    init_sentry(settings.otel_service_name_worker)
    init_tracing(settings.otel_service_name_worker)
    logger.info("worker_started")


async def on_shutdown(ctx):
    logger.info("worker_shutdown")


async def on_job_start(ctx):
    job_id = ctx.get("job_id", "unknown")
    logger.info("arq_job_dispatch", job_id=job_id)


async def on_job_end(ctx):
    job_id = ctx.get("job_id", "unknown")
    logger.info("arq_job_finished", job_id=job_id)


class WorkerSettings:
    timezone = UTC
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    functions = (
        embed_grc_artifact_task,
        run_agent_scan_task,
        run_ai_analysis_task,
        func(run_grc_proposal_task, timeout=120, max_tries=1),
    )
    cron_jobs = (
        cron(reap_stale_scans_task, second=0, run_at_startup=True, unique=True),
        cron(reconcile_grc_proposal_jobs_task, second=30, run_at_startup=True, unique=True),
    )
    if settings.advisory_refresh_enabled:
        cron_jobs += (
            cron(
                refresh_public_advisories_task,
                hour=15,
                minute=0,
                second=0,
                unique=True,
                max_tries=1,
                timeout=120,
            ),
        )
    if settings.grc_artifact_bucket:
        cron_jobs += (
            cron(reconcile_grc_upload_intent_task, second=10, unique=True),
            cron(purge_grc_artifact_task, minute=5, second=0, unique=True),
        )
        if settings.grc_artifact_clamd_socket:
            cron_jobs += (cron(process_grc_artifact_task, second=20, unique=True),)
    max_jobs = settings.worker_concurrency
    # The scan enforces its own deadline (and records timed_out); the ARQ timeout is a
    # backstop slightly above it.
    job_timeout = settings.scan_global_timeout_seconds + 120
    max_tries = settings.scan_max_attempts
    on_startup = on_startup
    on_shutdown = on_shutdown
    on_job_start = on_job_start
    on_job_end = on_job_end
