"""Model-agnostic structured inference for human-reviewed GRC proposals."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import httpx
from pydantic import BaseModel
from redis.asyncio import Redis

from .budget import Budget, BudgetExceeded, BudgetUnavailable, RedisBudget, TokenUsage
from .policy import (
    DataClassification,
    DeploymentPolicy,
    GatewayPolicyError,
    ProviderConfig,
    ProviderKind,
    TenantPolicy,
    load_deployment_policy,
)
from .providers import HttpProviders, InferenceRequest, InvalidProviderOutput, ProviderUnavailable

__all__ = [
    "BudgetExceeded",
    "BudgetUnavailable",
    "DataClassification",
    "Gateway",
    "GatewayPolicyError",
    "Generation",
    "InvalidProviderOutput",
    "ProviderUnavailable",
    "TenantPolicy",
    "build_gateway",
]

MAX_PROMPT_BYTES = 48_000
MAX_OUTPUT_TOKENS = 4096
MAX_ATTEMPTS_PER_PROVIDER = 2

TenantPolicyLoader = Callable[[UUID], Awaitable[TenantPolicy | None]]


@dataclass(frozen=True, slots=True)
class Generation[T: BaseModel]:
    output: T
    usage: TokenUsage
    cost_microusd: int
    provider_reported_usage: bool
    provider_id: str
    model: str
    reported_model: str | None
    prompt_version: str
    synthetic: bool


def _cost(provider: ProviderConfig, usage: TokenUsage) -> int:
    total = (
        usage.input_tokens * provider.input_price_microusd_per_million
        + usage.output_tokens * provider.output_price_microusd_per_million
    )
    return (total + 999_999) // 1_000_000


def _json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Repeated output key")
    return fields


def _invalid_json_constant(_: str) -> None:
    raise ValueError("Non-finite JSON number")


class Gateway:
    def __init__(
        self,
        deployment: DeploymentPolicy,
        budget: Budget,
        tenant_policy_loader: TenantPolicyLoader,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.deployment = deployment
        self.budget = budget
        self.tenant_policy_loader = tenant_policy_loader
        self.providers = HttpProviders(transport)

    async def tenant_policy(self, org_id: UUID) -> TenantPolicy:
        policy = await self.tenant_policy_loader(org_id)
        if policy is None:
            policy = self.deployment.default_policy()
        self.deployment.validate_tenant_policy(org_id, policy)
        return policy

    async def is_healthy(self, org_id: UUID, provider_id: str) -> bool:
        policy = await self.tenant_policy(org_id)
        provider = self.deployment.providers(org_id).get(provider_id)
        if provider is None or (policy.private_only and not provider.private):
            raise GatewayPolicyError(
                "Selected inference provider is unavailable under the tenant policy"
            )
        return await self.providers.is_healthy(provider)

    async def generate[T: BaseModel](
        self,
        *,
        org_id: UUID,
        use_case: str,
        classification: DataClassification,
        system: str,
        user: str,
        prompt_version: str,
        output_type: type[T],
        max_output_tokens: int = 1024,
        mock_output: dict[str, Any] | None = None,
    ) -> Generation[T]:
        if (
            type(max_output_tokens) is not int
            or not 1 <= max_output_tokens <= MAX_OUTPUT_TOKENS
            or not 0 < len(prompt_version) <= 100
            or not prompt_version.isprintable()
            or not isinstance(classification, DataClassification)
        ):
            raise GatewayPolicyError("Invalid inference request")

        policy = await self.tenant_policy(org_id)
        route = policy.routes.get(use_case)
        if route is None:
            raise GatewayPolicyError("No inference model is configured for this use case")
        registry = self.deployment.providers(org_id)
        candidates = [registry[provider_id] for provider_id in route.provider_ids()]
        eligible = [
            provider
            for provider in candidates
            if provider.private
            or (classification is DataClassification.PUBLIC and not policy.private_only)
        ]
        if not eligible:
            raise GatewayPolicyError("Data classification prohibits the configured provider route")

        schema = json.dumps(
            output_type.model_json_schema(), ensure_ascii=False, separators=(",", ":")
        )
        full_system = (
            f"{system}\nReturn exactly one JSON object matching this schema. "
            f"Do not use tools or add prose.\n{schema}"
        )
        # UTF-8 byte count plus a fixed envelope allowance deliberately over-reserves
        # common tokenizers. Provider-reported counts are reconciled when available.
        prompt_bytes = len(full_system.encode("utf-8")) + len(user.encode("utf-8"))
        if prompt_bytes > MAX_PROMPT_BYTES:
            raise GatewayPolicyError("Inference prompt exceeds the byte limit")
        estimate = TokenUsage(prompt_bytes + 512, max_output_tokens)
        request = InferenceRequest(full_system, user, max_output_tokens)

        for provider in eligible:
            for attempt in range(MAX_ATTEMPTS_PER_PROVIDER):
                try:
                    return await self._attempt(
                        org_id,
                        policy,
                        provider,
                        request,
                        estimate,
                        prompt_version,
                        output_type,
                        mock_output,
                    )
                except ProviderUnavailable as error:
                    if not error.retryable or attempt == MAX_ATTEMPTS_PER_PROVIDER - 1:
                        break
        raise ProviderUnavailable()

    async def _attempt[T: BaseModel](
        self,
        org_id: UUID,
        policy: TenantPolicy,
        provider: ProviderConfig,
        request: InferenceRequest,
        estimate: TokenUsage,
        prompt_version: str,
        output_type: type[T],
        mock_output: dict[str, Any] | None,
    ) -> Generation[T]:
        synthetic = provider.kind is ProviderKind.MOCK
        if synthetic and mock_output is None:
            raise GatewayPolicyError("This use case has no configured synthetic response")

        estimate_cost = _cost(provider, estimate)
        reservation = await self.budget.reserve(
            org_id,
            tokens=estimate.total,
            cost_microusd=estimate_cost,
            token_limit=policy.daily_token_limit,
            cost_limit_microusd=policy.daily_cost_limit_microusd,
        )

        reported_model = None
        provider_reported_usage = False
        usage = estimate
        cost = estimate_cost
        try:
            if synthetic:
                output_json = json.dumps(mock_output, allow_nan=False)
            else:
                response = await self.providers.generate(provider, request)
                output_json = response.text
                reported_model = response.reported_model
                if response.usage is not None:
                    provider_reported_usage = True
                    usage = response.usage
                    cost = _cost(provider, usage)
                    await self.budget.settle(reservation, usage=usage, cost_microusd=cost)

            # Check duplicate object members, then keep Pydantic's JSON-mode parsing
            # for values such as UUIDs or dates while rejecting type coercions.
            json.loads(
                output_json, object_pairs_hook=_json_object, parse_constant=_invalid_json_constant
            )
            output = output_type.model_validate_json(output_json, strict=True)
        except (ValueError, TypeError, RecursionError):
            raise InvalidProviderOutput(
                "Provider output does not match the requested schema"
            ) from None
        return Generation(
            output=output,
            usage=usage,
            cost_microusd=cost,
            provider_reported_usage=provider_reported_usage,
            provider_id=provider.id,
            model=provider.model,
            reported_model=reported_model,
            prompt_version=prompt_version,
            synthetic=synthetic,
        )


def build_gateway(
    redis: Redis,
    tenant_policy_loader: TenantPolicyLoader,
    *,
    deployment: DeploymentPolicy | None = None,
) -> Gateway:
    policy = deployment if deployment is not None else load_deployment_policy()
    return Gateway(policy, RedisBudget(redis), tenant_policy_loader)
