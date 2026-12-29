"""Bounded private embedding calls through deployment and tenant inference policy."""

import asyncio
import json
from math import isfinite
from uuid import UUID

import httpx

from orchestrasecai.ai.grc_gateway.budget import Budget, TokenUsage
from orchestrasecai.ai.grc_gateway.policy import (
    DeploymentPolicy,
    GatewayPolicyError,
    ProviderKind,
    TenantPolicy,
)
from orchestrasecai.ai.grc_gateway.providers import HttpProviders, ProviderUnavailable

DIMENSIONS = 384
MAX_TEXT_BYTES = 8192
MAX_RESPONSE_BYTES = 32_000


async def embed_private_text(
    *,
    org_id: UUID,
    text: str,
    deployment: DeploymentPolicy,
    tenant: TenantPolicy,
    budget: Budget,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[str, list[float]]:
    """Generate one vector only when the tenant selected a private compatible provider."""
    deployment.validate_tenant_policy(org_id, tenant)
    route = tenant.routes.get("artifact_embedding")
    if route is None or route.fallback is not None:
        raise GatewayPolicyError("Configure one private artifact embedding provider")
    provider = deployment.providers(org_id)[route.primary]
    if (
        not provider.private
        or provider.input_price_microusd_per_million
        or provider.output_price_microusd_per_million
        or provider.kind not in {ProviderKind.OPENAI_COMPATIBLE, ProviderKind.VLLM}
    ):
        raise GatewayPolicyError("Artifact embeddings require a private compatible provider")
    encoded = text.encode("utf-8")
    if not encoded or len(encoded) > MAX_TEXT_BYTES:
        raise GatewayPolicyError("Artifact chunk exceeds the embedding input bound")
    model_id = f"{provider.id}@{provider.model}"
    if len(model_id) > 80:
        raise GatewayPolicyError("Embedding model identity exceeds the storage bound")
    usage = TokenUsage(len(encoded) + 512, 0)
    reservation = await budget.reserve(
        org_id,
        tokens=usage.total,
        cost_microusd=0,
        token_limit=tenant.daily_token_limit,
        cost_limit_microusd=tenant.daily_cost_limit_microusd,
    )
    adapter = HttpProviders(transport)
    try:
        async with (
            asyncio.timeout(12),
            adapter._client(12) as client,
            client.stream(
                "POST",
                adapter._endpoint(provider, "embeddings"),
                json={"model": provider.model, "input": text},
                headers=adapter._headers(provider),
            ) as response,
        ):
            if response.status_code != 200:
                raise ProviderUnavailable(retryable=response.status_code in {429, 502, 503, 504})
            if response.headers.get("content-encoding", "identity").lower() != "identity":
                raise ValueError("Unsupported embedding response encoding")
            data = bytearray()
            async for chunk in response.aiter_bytes(chunk_size=8192):
                if len(data) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise ValueError("Embedding response exceeded the byte limit")
                data.extend(chunk)
    except (httpx.HTTPError, OSError, TimeoutError):
        raise ProviderUnavailable() from None
    try:
        envelope = json.loads(data)
        (item,) = envelope["data"]
        vector = item["embedding"]
        if (
            envelope.get("model", provider.model) != provider.model
            or not isinstance(vector, list)
            or len(vector) != DIMENSIONS
            or not all(type(value) in (int, float) and isfinite(value) for value in vector)
            or not any(vector)
        ):
            raise ValueError
    except (KeyError, TypeError, ValueError, RecursionError):
        raise ValueError("Invalid embedding response") from None
    await budget.settle(reservation, usage=usage, cost_microusd=0)
    return model_id, [float(value) for value in vector]
