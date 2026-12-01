"""Deployment-owned provider registry and tenant-owned routing choices."""

import json
import os
from enum import StrEnum
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address
from typing import Annotated, Self
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from orchestrasecai.config import AppEnvironment, get_settings

ProviderId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,47}$")]
UseCase = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
SecretRef = Annotated[str, StringConstraints(pattern=r"^GRC_AI_SECRET_[A-Z0-9_]{1,64}$")]
MAX_DAILY_TOKENS = 1_000_000_000
MAX_DAILY_COST_MICROUSD = 1_000_000_000
MAX_PRICE_PER_MILLION = 1_000_000_000


class GatewayPolicyError(RuntimeError):
    """Policy is missing, invalid or precludes the requested use."""


class DataClassification(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    RESTRICTED = "restricted"


class ProviderKind(StrEnum):
    MOCK = "mock"
    OPENAI_COMPATIBLE = "openai_compatible"
    VLLM = "vllm"
    OLLAMA = "ollama"
    ANTHROPIC = "anthropic"


_PRIVATE_V4 = (
    IPv4Network("10.0.0.0/8"),
    IPv4Network("172.16.0.0/12"),
    IPv4Network("192.168.0.0/16"),
)
_PRIVATE_V6 = IPv6Network("fc00::/7")


def is_private_inference_host(host: str) -> bool:
    # Do not trust a DNS name as proof of privacy, or accept link-local metadata hosts.
    if "%" in host:
        return False
    try:
        address = ip_address(host)
    except ValueError:
        return False
    if address.is_loopback:
        return True
    if isinstance(address, IPv4Address):
        return any(address in network for network in _PRIVATE_V4)
    return isinstance(address, IPv6Address) and address in _PRIVATE_V6


def is_external_inference_host(host: str) -> bool:
    """External providers require a DNS name outside local naming zones."""
    name = host.lower().rstrip(".")
    if (
        "." not in name
        or name == "localhost"
        or name.endswith((".localhost", ".local", ".internal", ".home.arpa"))
    ):
        return False
    try:
        ip_address(name)
    except ValueError:
        return True
    return False


class ProviderConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    id: ProviderId
    kind: ProviderKind
    model: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    private: bool = True
    base_url: Annotated[str, StringConstraints(max_length=1024)] | None = None
    secret_env: SecretRef | None = Field(default=None, repr=False)
    allowed_org_ids: frozenset[UUID] | None = None
    input_price_microusd_per_million: int = Field(default=0, ge=0, le=MAX_PRICE_PER_MILLION)
    output_price_microusd_per_million: int = Field(default=0, ge=0, le=MAX_PRICE_PER_MILLION)

    @model_validator(mode="after")
    def validate_destination(self) -> Self:
        if self.kind is ProviderKind.MOCK:
            if self.base_url is not None or self.secret_env is not None or not self.private:
                raise ValueError("Mock providers must be private and have no endpoint or secret")
            return self
        if self.base_url is None:
            raise ValueError("Inference provider requires an endpoint")
        if (
            self.base_url != self.base_url.strip()
            or any(ord(char) < 33 for char in self.base_url)
            or any(char in self.base_url for char in ("\\", "%", "?", "#"))
        ):
            raise ValueError("Invalid inference provider URL")
        parsed = urlsplit(self.base_url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port == 0
            or "//" in parsed.path
            or any(part in {".", ".."} for part in parsed.path.split("/"))
        ):
            raise ValueError("Invalid inference provider URL")
        if self.private:
            if not is_private_inference_host(parsed.hostname):
                raise ValueError("Private inference requires a literal loopback or private address")
        else:
            if parsed.scheme != "https" or not is_external_inference_host(parsed.hostname):
                raise ValueError("External inference requires HTTPS")
            if self.secret_env is None:
                raise ValueError("External inference requires an explicit deployment secret")
            if not (
                self.input_price_microusd_per_million and self.output_price_microusd_per_million
            ):
                raise ValueError("External provider requires configured input and output prices")
        if self.kind is ProviderKind.ANTHROPIC and self.secret_env is None:
            raise ValueError("Anthropic requires an explicit deployment secret")
        return self

    def allows_org(self, org_id: UUID) -> bool:
        return self.allowed_org_ids is None or org_id in self.allowed_org_ids


class ProviderRoute(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    primary: ProviderId
    fallback: ProviderId | None = None

    @model_validator(mode="after")
    def distinct_providers(self) -> Self:
        if self.primary == self.fallback:
            raise ValueError("Primary and fallback providers must differ")
        return self

    def provider_ids(self) -> tuple[str, ...]:
        return (self.primary, self.fallback) if self.fallback else (self.primary,)


class TenantPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    private_only: bool = Field(default=True, strict=True)
    daily_token_limit: int = Field(default=150_000, ge=0, le=MAX_DAILY_TOKENS, strict=True)
    daily_cost_limit_microusd: int = Field(default=0, ge=0, le=MAX_DAILY_COST_MICROUSD, strict=True)
    routes: dict[UseCase, ProviderRoute] = Field(default_factory=dict, max_length=24)


class DeploymentPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    demo: bool = False
    provider_configs: tuple[ProviderConfig, ...] = Field(default=(), max_length=40)
    daily_token_ceiling: int = Field(default=1_000_000, ge=0, le=MAX_DAILY_TOKENS)
    daily_cost_ceiling_microusd: int = Field(default=5_000_000, ge=0, le=MAX_DAILY_COST_MICROUSD)

    @model_validator(mode="after")
    def unique_providers(self) -> Self:
        ids = [provider.id for provider in self.provider_configs]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate inference provider IDs")
        if not self.demo and any(
            provider.kind is ProviderKind.MOCK for provider in self.provider_configs
        ):
            raise ValueError("Mock inference requires explicit demo mode")
        if self.demo and "mock" in ids:
            raise ValueError("The demo provider ID mock is reserved")
        return self

    def providers(self, org_id: UUID) -> dict[str, ProviderConfig]:
        result = {
            provider.id: provider
            for provider in self.provider_configs
            if provider.allows_org(org_id)
        }
        if self.demo:
            result["mock"] = ProviderConfig(
                id="mock", kind=ProviderKind.MOCK, model="grc-fixture-v1"
            )
        return result

    def default_policy(self) -> TenantPolicy:
        routes = {"assessment_proposal": ProviderRoute(primary="mock")} if self.demo else {}
        return TenantPolicy(
            daily_token_limit=min(150_000, self.daily_token_ceiling),
            routes=routes,
        )

    def validate_tenant_policy(self, org_id: UUID, policy: TenantPolicy) -> None:
        if (
            policy.daily_token_limit > self.daily_token_ceiling
            or policy.daily_cost_limit_microusd > self.daily_cost_ceiling_microusd
        ):
            raise GatewayPolicyError("AI budget exceeds the deployment ceiling")
        providers = self.providers(org_id)
        for route in policy.routes.values():
            choices = [providers.get(provider_id) for provider_id in route.provider_ids()]
            if any(choice is None for choice in choices):
                raise GatewayPolicyError(
                    "Selected inference provider is unavailable to this organization"
                )
            if policy.private_only and any(choice and not choice.private for choice in choices):
                raise GatewayPolicyError("Private-only policy requires private providers")


def load_deployment_policy() -> DeploymentPolicy:
    """Read operators' allowlist. Reject malformed configuration without leaking values."""
    settings = get_settings()
    try:
        demo = json.loads(os.environ.get("GRC_AI_DEMO", "false").lower())
        if type(demo) is not bool or (demo and settings.app_env is AppEnvironment.production):
            raise ValueError("Invalid demo mode")
        return DeploymentPolicy(
            demo=demo,
            provider_configs=json.loads(os.environ.get("GRC_AI_PROVIDERS_JSON", "[]")),
            daily_token_ceiling=int(os.environ.get("GRC_AI_DAILY_TOKEN_CEILING", "1000000")),
            daily_cost_ceiling_microusd=int(
                os.environ.get("GRC_AI_DAILY_COST_CEILING_MICROUSD", "5000000")
            ),
        )
    except (ValueError, TypeError, ValidationError):
        raise GatewayPolicyError("Invalid AI deployment configuration") from None
