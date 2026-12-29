"""Private embedding calls respect tenant routing, bounds and budget."""

from uuid import uuid4

import httpx
import pytest

from orchestrasecai.ai.grc_gateway.budget import TokenUsage
from orchestrasecai.ai.grc_gateway.embeddings import embed_private_text
from orchestrasecai.ai.grc_gateway.policy import (
    DeploymentPolicy,
    GatewayPolicyError,
    ProviderConfig,
    ProviderKind,
    ProviderRoute,
    TenantPolicy,
)


class Budget:
    def __init__(self):
        self.reserved = 0
        self.settled = 0

    async def reserve(self, _org, *, tokens, **_kwargs):
        self.reserved += tokens
        return object()

    async def settle(self, _reservation, *, usage: TokenUsage, cost_microusd):
        assert cost_microusd == 0
        self.settled += usage.total


@pytest.mark.asyncio
async def test_private_embedding_enforces_model_and_budget():
    provider = ProviderConfig(
        id="local",
        kind=ProviderKind.OPENAI_COMPATIBLE,
        model="embed-v1",
        private=True,
        base_url="http://127.0.0.1:59002/v1",
    )
    deployment = DeploymentPolicy(provider_configs=(provider,))
    tenant = TenantPolicy(routes={"artifact_embedding": ProviderRoute(primary="local")})
    budget = Budget()

    def respond(request):
        assert request.url.path == "/v1/embeddings"
        assert request.read().decode().find("synthetic evidence") >= 0
        return httpx.Response(
            200,
            json={
                "model": "embed-v1",
                "data": [{"embedding": [1.0] + [0.0] * 383}],
            },
        )

    model, vector = await embed_private_text(
        org_id=uuid4(),
        text="synthetic evidence",
        deployment=deployment,
        tenant=tenant,
        budget=budget,
        transport=httpx.MockTransport(respond),
    )
    assert model == "local@embed-v1" and len(vector) == 384
    assert budget.reserved == budget.settled > 0


@pytest.mark.asyncio
async def test_embedding_route_and_response_fail_closed():
    provider = ProviderConfig(
        id="local",
        kind=ProviderKind.OPENAI_COMPATIBLE,
        model="embed-v1",
        private=True,
        base_url="http://127.0.0.1:59002/v1",
    )
    deployment = DeploymentPolicy(provider_configs=(provider,))
    budget = Budget()
    with pytest.raises(GatewayPolicyError):
        await embed_private_text(
            org_id=uuid4(),
            text="example",
            deployment=deployment,
            tenant=TenantPolicy(),
            budget=budget,
        )
    assert budget.reserved == 0
    tenant = TenantPolicy(routes={"artifact_embedding": ProviderRoute(primary="local")})
    with pytest.raises(ValueError, match="Invalid embedding response"):
        await embed_private_text(
            org_id=uuid4(),
            text="example",
            deployment=deployment,
            tenant=tenant,
            budget=budget,
            transport=httpx.MockTransport(
                lambda _request: httpx.Response(
                    200, json={"model": "embed-v1", "data": [{"embedding": [0.0] * 384}]}
                )
            ),
        )
    assert budget.reserved > 0 and budget.settled == 0
