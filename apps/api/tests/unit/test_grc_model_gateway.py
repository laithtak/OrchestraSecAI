import json
from dataclasses import dataclass, field
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from orchestrasecai.ai.grc_gateway import (
    BudgetExceeded,
    BudgetUnavailable,
    DataClassification,
    Gateway,
    GatewayPolicyError,
    InvalidProviderOutput,
    ProviderUnavailable,
    TenantPolicy,
)
from orchestrasecai.ai.grc_gateway.budget import Reservation, TokenUsage
from orchestrasecai.ai.grc_gateway.policy import (
    DeploymentPolicy,
    ProviderConfig,
    ProviderKind,
    ProviderRoute,
    load_deployment_policy,
)

ORG = UUID("998873bc-6878-4d67-bd72-4f79df9bd53e")


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    count: int


@dataclass
class RecordingBudget:
    unavailable: bool = False
    reservations: list[tuple[UUID, int, int]] = field(default_factory=list)
    settlements: list[tuple[TokenUsage, int]] = field(default_factory=list)

    async def reserve(
        self, org_id, *, tokens, cost_microusd, token_limit, cost_limit_microusd
    ) -> Reservation:
        if self.unavailable:
            raise BudgetUnavailable("Unreachable fixture budget")
        if tokens > token_limit or cost_microusd > cost_limit_microusd:
            raise BudgetExceeded("Fixture budget exceeded")
        self.reservations.append((org_id, tokens, cost_microusd))
        return Reservation("fixture", str(uuid4()), tokens, cost_microusd)

    async def settle(self, reservation, *, usage, cost_microusd):
        self.settlements.append((usage, cost_microusd))


@pytest.fixture
def gateway(monkeypatch):
    monkeypatch.setenv("GRC_AI_SECRET_COMMERCIAL", "fixture-secret")

    def make(
        *providers,
        primary="local",
        fallback=None,
        private_only=True,
        demo=False,
        budget=None,
        transport=None,
        token_limit=50_000,
    ):
        async def load_policy(_):
            if demo:
                return None
            return TenantPolicy(
                private_only=private_only,
                daily_token_limit=token_limit,
                daily_cost_limit_microusd=100_000,
                routes={"assessment_proposal": ProviderRoute(primary=primary, fallback=fallback)},
            )

        return Gateway(
            DeploymentPolicy(demo=demo, provider_configs=providers),
            budget or RecordingBudget(),
            load_policy,
            transport=httpx.MockTransport(transport) if transport else None,
        )

    return make


def local_provider(kind=ProviderKind.VLLM):
    return ProviderConfig(
        id="local", kind=kind, base_url="http://127.0.0.1:8001/v1", model="local-1"
    )


def commercial_provider(kind=ProviderKind.OPENAI_COMPATIBLE, **kwargs):
    return ProviderConfig(
        id="commercial",
        kind=kind,
        base_url="https://model.example.test/v1",
        model="provider-1",
        private=False,
        secret_env="GRC_AI_SECRET_COMMERCIAL",
        input_price_microusd_per_million=1_000_000,
        output_price_microusd_per_million=2_000_000,
        **kwargs,
    )


async def generate(gateway, classification=DataClassification.INTERNAL, **kwargs):
    return await gateway.generate(
        org_id=ORG,
        use_case="assessment_proposal",
        classification=classification,
        system="Return a bounded proposal",
        user="Synthetic evidence fixture",
        prompt_version="assessment-proposal-v1",
        output_type=Draft,
        **kwargs,
    )


def openai_response(content='{"count":2}', finish="stop"):
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 30, "completion_tokens": 6},
            "model": "reported-version-1",
        },
    )


@pytest.mark.parametrize("kind", [ProviderKind.VLLM, ProviderKind.OLLAMA])
async def test_local_compatible_wire_contract_and_reported_usage(gateway, kind):
    def responder(request):
        assert str(request.url) == "http://127.0.0.1:8001/v1/chat/completions"
        assert "authorization" not in request.headers
        body = json.loads(request.content)
        assert body["model"] == "local-1"
        assert body["messages"][0]["role"] == "system"
        assert "Return exactly one JSON object" in body["messages"][0]["content"]
        assert body["messages"][1]["content"] == "Synthetic evidence fixture"
        assert not body["stream"] and "tools" not in body
        assert body["max_tokens"] == 1024
        return openai_response()

    budget = RecordingBudget()
    model = gateway(local_provider(kind), transport=responder, budget=budget)
    result = await generate(model)
    assert result.output == Draft(count=2)
    assert result.model == "local-1" and result.reported_model == "reported-version-1"
    assert result.prompt_version == "assessment-proposal-v1"
    assert not result.synthetic and result.provider_reported_usage
    assert result.usage == TokenUsage(30, 6)
    assert budget.reservations[0][0] == ORG
    assert budget.settlements == [(TokenUsage(30, 6), 0)]


async def test_explicit_public_route_can_use_compatible_commercial_provider(gateway):
    def responder(request):
        assert request.url.host == "model.example.test"
        assert request.headers["authorization"] == "Bearer fixture-secret"
        return openai_response()

    model = gateway(
        commercial_provider(), primary="commercial", private_only=False, transport=responder
    )
    result = await generate(model, DataClassification.PUBLIC)
    assert result.cost_microusd == 42


async def test_anthropic_transport_and_cached_usage_accounting(gateway):
    def responder(request):
        assert str(request.url) == "https://model.example.test/v1/messages"
        assert request.headers["x-api-key"] == "fixture-secret"
        assert request.headers["anthropic-version"] == "2023-06-01"
        body = json.loads(request.content)
        assert body["messages"] == [{"role": "user", "content": "Synthetic evidence fixture"}]
        assert "system" in body and "tools" not in body
        return httpx.Response(
            200,
            json={
                "model": "fixture-anthropic",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": '{"count":4}'}],
                "usage": {
                    "input_tokens": 7,
                    "output_tokens": 4,
                    "cache_creation_input_tokens": 12,
                    "cache_read_input_tokens": 3,
                },
            },
        )

    model = gateway(
        commercial_provider(ProviderKind.ANTHROPIC),
        primary="commercial",
        private_only=False,
        transport=responder,
    )
    result = await generate(model, DataClassification.PUBLIC)
    assert result.output.count == 4
    assert result.usage == TokenUsage(22, 4)
    assert result.cost_microusd == 30


@pytest.mark.parametrize(
    "classification", [DataClassification.INTERNAL, DataClassification.RESTRICTED]
)
async def test_nonpublic_never_falls_back_to_external_provider(gateway, classification):
    hosts = []

    def responder(request):
        hosts.append(request.url.host)
        return httpx.Response(503)

    model = gateway(
        local_provider(),
        commercial_provider(),
        fallback="commercial",
        private_only=False,
        transport=responder,
    )
    with pytest.raises(ProviderUnavailable):
        await generate(model, classification)
    assert hosts == ["127.0.0.1", "127.0.0.1"]


async def test_private_only_fails_closed_even_when_content_is_public(gateway):
    model = gateway(
        local_provider(),
        commercial_provider(),
        fallback="commercial",
        transport=lambda _: pytest.fail("Invalid policy must never call provider"),
    )
    with pytest.raises(GatewayPolicyError, match="Private-only"):
        await generate(model, DataClassification.PUBLIC)
    with pytest.raises(GatewayPolicyError, match="Private-only"):
        await model.is_healthy(ORG, "commercial")


async def test_public_fallback_is_explicit_and_budgeted_per_attempt(gateway):
    hosts = []

    def responder(request):
        hosts.append(request.url.host)
        if request.url.host == "127.0.0.1":
            return httpx.Response(503)
        return openai_response()

    budget = RecordingBudget()
    model = gateway(
        local_provider(),
        commercial_provider(),
        fallback="commercial",
        private_only=False,
        transport=responder,
        budget=budget,
    )
    result = await generate(model, DataClassification.PUBLIC)
    assert hosts == ["127.0.0.1", "127.0.0.1", "model.example.test"]
    assert len(budget.reservations) == 3
    assert result.provider_id == "commercial"


@pytest.mark.parametrize(
    ("content", "finish"),
    [
        ('{"count":"2"}', "stop"),
        ('{"count":2,"count":3}', "stop"),
        ('{"count":2,"undocumented":1}', "stop"),
        ('{"count":2}', "length"),
        ('{"count":NaN}', "stop"),
    ],
)
async def test_schema_or_protocol_failure_is_not_retried(gateway, content, finish):
    hosts = []

    def responder(request):
        hosts.append(request.url.host)
        return openai_response(content, finish)

    model = gateway(
        local_provider(),
        commercial_provider(),
        fallback="commercial",
        private_only=False,
        transport=responder,
    )
    with pytest.raises(InvalidProviderOutput):
        await generate(model, DataClassification.PUBLIC)
    assert hosts == ["127.0.0.1"]


async def test_redirects_do_not_forward_secret_or_document(gateway):
    hosts = []

    def responder(request):
        hosts.append(request.url.host)
        return httpx.Response(307, headers={"location": "https://other.example.test/"})

    model = gateway(
        commercial_provider(), primary="commercial", private_only=False, transport=responder
    )
    with pytest.raises(ProviderUnavailable):
        await generate(model, DataClassification.PUBLIC)
    assert hosts == ["model.example.test"]


async def test_missing_and_unavailable_budget_block_network(gateway):
    disabled = gateway(
        local_provider(),
        token_limit=1,
        transport=lambda _: pytest.fail("No provider call is allowed over budget"),
    )
    with pytest.raises(BudgetExceeded):
        await generate(disabled)
    unavailable = gateway(
        local_provider(),
        budget=RecordingBudget(unavailable=True),
        transport=lambda _: pytest.fail("No provider call is allowed without accounting"),
    )
    with pytest.raises(BudgetUnavailable):
        await generate(unavailable)


async def test_mock_is_reproducible_validated_and_marked_synthetic(gateway):
    model = gateway(demo=True, transport=lambda _: pytest.fail("Mock emits no requests"))
    result = await generate(model, mock_output={"count": 2})
    assert result.output.count == 2 and result.synthetic
    assert not result.provider_reported_usage and result.cost_microusd == 0
    assert await model.is_healthy(ORG, "mock")
    with pytest.raises(InvalidProviderOutput):
        await generate(model, mock_output={"count": "invalid"})


async def test_org_scoping_blocks_private_catalog_entry_from_other_tenant(gateway):
    model = gateway(
        commercial_provider(allowed_org_ids={uuid4()}),
        primary="commercial",
        private_only=False,
        transport=lambda _: pytest.fail("Provider is not assigned to this organization"),
    )
    with pytest.raises(GatewayPolicyError, match="unavailable"):
        await generate(model, DataClassification.PUBLIC)


async def test_health_uses_fixed_resource_and_does_not_send_evidence(gateway):
    def responder(request):
        assert request.method == "GET"
        assert request.url.path == "/v1/models"
        assert request.content == b""
        return httpx.Response(200)

    model = gateway(local_provider(), transport=responder)
    assert await model.is_healthy(ORG, "local")


@pytest.mark.parametrize(
    "host", ["169.254.169.254", "external.example.test", "8.8.8.8", "100.64.0.1"]
)
def test_private_provider_requires_literal_approved_address(host):
    with pytest.raises(ValidationError):
        ProviderConfig(
            id="bad", kind=ProviderKind.OLLAMA, base_url=f"http://{host}/v1", model="bad"
        )


def test_operator_configuration_does_not_reflect_values(monkeypatch):
    monkeypatch.setenv("GRC_AI_PROVIDERS_JSON", '["accidentally-pasted-secret"]')
    with pytest.raises(GatewayPolicyError) as error:
        load_deployment_policy()
    assert "accidentally-pasted-secret" not in str(error.value)


class LargeResponse(httpx.AsyncByteStream):
    async def __aiter__(self):
        for _ in range(32):
            yield b" " * 16_384


async def test_response_size_exceeds_wire_budget(gateway):
    model = gateway(
        local_provider(),
        transport=lambda _: httpx.Response(200, stream=LargeResponse()),
    )
    with pytest.raises(InvalidProviderOutput, match="byte limit"):
        await generate(model)


class EncodedResponse(httpx.AsyncByteStream):
    async def __aiter__(self):
        pytest.fail("Unsupported content-encoding should be rejected before reading content")
        yield b""


async def test_response_compression_is_refused_before_reading(gateway):
    model = gateway(
        local_provider(),
        transport=lambda _: httpx.Response(
            200, headers={"content-encoding": "gzip"}, stream=EncodedResponse()
        ),
    )
    with pytest.raises(InvalidProviderOutput, match="encoding"):
        await generate(model)
