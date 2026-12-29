from enum import Enum
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class AppEnvironment(str, Enum):
    development = "development"
    test = "test"
    production = "production"


class ProductionConfigurationError(RuntimeError):
    """Raised when production is configured with known unsafe values."""


_DEVELOPMENT_JWT_SECRETS = {
    "change-me",
    "change-me-in-production-use-openssl-rand-hex-32",
}
_DEVELOPMENT_DATABASE_USERNAME = "orchestrasec"
_DEVELOPMENT_DATABASE_PASSWORD = "orchestrasec"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: AppEnvironment = AppEnvironment.development

    database_url: str = (
        "postgresql+asyncpg://orchestrasec:orchestrasec@localhost:5432/orchestrasecai"
    )
    database_url_sync: str = "postgresql://orchestrasec:orchestrasec@localhost:5432/orchestrasecai"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change-me"
    jwt_access_expire_minutes: int = 15
    jwt_refresh_expire_days: int = 7

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000"

    worker_concurrency: int = 2
    advisory_refresh_enabled: bool = False
    scan_global_timeout_seconds: int = 1800
    # Durable scan lifecycle (see docs/scan-lifecycle.md).
    scan_max_attempts: int = 2
    scan_lease_seconds: int = 120
    scan_heartbeat_seconds: int = 20
    scan_requeue_after_seconds: int = 120
    scan_queue_max_age_seconds: int = 3600
    # Per-scan network budgets enforced by the egress transport.
    scan_max_requests: int = 2000
    scan_max_response_bytes: int = 1_000_000
    # Active (non-passive) probes require this deployment flag AND a per-scan opt-in
    # by a user holding the scans:active permission on a verified target.
    active_probes_allowed: bool = False

    # Domain ownership verification (DNS TXT challenge).
    domain_verification_challenge_ttl_hours: int = 72
    domain_verification_max_age_days: int = 30
    domain_verification_check_cooldown_seconds: int = 10
    domain_verification_dns_timeout_seconds: float = 5.0
    # Optional comma-separated resolver IPs; empty uses the system resolver configuration.
    domain_verification_nameservers: str = ""

    vllm_base_url: str = "http://localhost:8000/v1"
    vllm_model: str = "meta-llama/Llama-3.1-8B-Instruct"
    mock_ai: bool = True
    qdrant_enabled: bool = False
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""

    grc_evidence_validity_days: int = Field(default=90, ge=1, le=3650)
    grc_artifact_max_bytes: int = Field(default=50 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    grc_artifact_bucket: str = ""
    grc_artifact_s3_endpoint: str = ""
    grc_artifact_s3_region: str = "us-east-1"
    grc_artifact_clamd_socket: str = ""
    grc_artifact_retention_days: int = Field(default=365, ge=1, le=3650)
    grc_artifact_ocr_enabled: bool = False
    grc_artifact_ocr_language: Literal["eng", "ara", "eng+ara"] = "eng"

    multi_tenant_enabled: bool = False

    rate_limit_requests_per_minute: int = 120
    rate_limit_scans_per_day: int = 50
    rate_limit_fail_open: bool = True

    log_level: str = "INFO"
    sentry_dsn: str = ""
    sentry_environment: str = "development"
    otel_enabled: bool = True
    otel_service_name_api: str = "orchestrasecai-api"
    otel_service_name_worker: str = "orchestrasecai-worker"
    otel_exporter_otlp_endpoint: str = ""
    trusted_proxy_depth: int = 0

    agent_max_iterations: int = 10
    agent_max_tools_per_plan: int = 8
    nvd_api_base_url: str = "https://services.nvd.nist.gov/rest/json"
    nvd_api_key: str = ""

    seed_admin_email: str = "admin@orchestrasec.local"
    seed_admin_password: str = "changeme123"
    seed_enabled: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def domain_verification_nameserver_list(self) -> list[str]:
        return [ns.strip() for ns in self.domain_verification_nameservers.split(",") if ns.strip()]


def _uses_development_database_credentials(value: str) -> bool:
    try:
        url = make_url(value)
    except ArgumentError:
        return False
    return (
        url.username == _DEVELOPMENT_DATABASE_USERNAME
        and url.password == _DEVELOPMENT_DATABASE_PASSWORD
    )


def _valid_origin(origin: str) -> bool:
    if any(c.isspace() or ord(c) < 32 or c in "*@/?#\\" for c in origin.removeprefix("https://")):
        return False
    try:
        parsed = urlsplit(origin)
        return (
            origin.startswith("https://")
            and bool(parsed.hostname)
            and not parsed.netloc.endswith(":")
            and parsed.port != 0
        )
    except ValueError:
        return False


def validate_production_safety(settings: Settings) -> None:
    """Validate deterministic security invariants for a production process."""
    if settings.app_env is not AppEnvironment.production:
        return

    violations: list[str] = []
    jwt_secret_bytes = len(settings.jwt_secret.strip().encode("utf-8"))
    if settings.jwt_secret.strip() in _DEVELOPMENT_JWT_SECRETS or jwt_secret_bytes < 32:
        violations.append(
            "JWT_SECRET must be a non-placeholder secret of at least 32 bytes in production."
        )
    if _uses_development_database_credentials(settings.database_url):
        violations.append(
            "DATABASE_URL must not use the documented development database credentials "
            "in production."
        )
    if _uses_development_database_credentials(settings.database_url_sync):
        violations.append(
            "DATABASE_URL_SYNC must not use the documented development database credentials "
            "in production."
        )
    if settings.seed_enabled:
        violations.append("SEED_ENABLED must be false in production.")
    if settings.mock_ai:
        violations.append("MOCK_AI must be false in production.")
    if any(not _valid_origin(origin) for origin in settings.cors_origin_list):
        violations.append("CORS_ORIGINS must contain only explicit HTTPS origins in production.")
    if settings.active_probes_allowed:
        violations.append("ACTIVE_PROBES_ALLOWED must be false in production.")
    for name in (
        "jwt_access_expire_minutes",
        "jwt_refresh_expire_days",
        "worker_concurrency",
        "rate_limit_requests_per_minute",
        "rate_limit_scans_per_day",
        "scan_heartbeat_seconds",
        "scan_global_timeout_seconds",
        "scan_max_requests",
        "scan_max_response_bytes",
        "agent_max_iterations",
        "agent_max_tools_per_plan",
    ):
        if getattr(settings, name) <= 0:
            violations.append(f"{name.upper()} must be positive in production.")
    if settings.trusted_proxy_depth < 0:
        violations.append("TRUSTED_PROXY_DEPTH must be non-negative in production.")
    if settings.rate_limit_fail_open:
        violations.append("RATE_LIMIT_FAIL_OPEN must be false in production.")
    if settings.scan_max_attempts < 1 or settings.scan_max_attempts > 5:
        violations.append("SCAN_MAX_ATTEMPTS must be between 1 and 5 in production.")
    if settings.scan_lease_seconds <= settings.scan_heartbeat_seconds * 2:
        violations.append(
            "SCAN_LEASE_SECONDS must exceed twice SCAN_HEARTBEAT_SECONDS in production."
        )

    if violations:
        details = "\n".join(f"- {message}" for message in violations)
        raise ProductionConfigurationError(f"Production configuration invalid:\n{details}")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    validate_production_safety(settings)
    return settings
