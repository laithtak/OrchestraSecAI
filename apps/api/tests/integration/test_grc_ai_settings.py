import asyncio
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select

from orchestrasecai.ai.grc_gateway import BudgetExceeded
from orchestrasecai.ai.grc_gateway.budget import RedisBudget, TokenUsage
from orchestrasecai.api.v1.grc_ai_settings import router
from orchestrasecai.config import get_settings
from orchestrasecai.persistence.session import get_db
from orchestrasecai.persistence.tables.audit import AuditLog

BASE = "/api/v1/grc/ai"


@pytest_asyncio.fixture
async def gateway_redis():
    async with Redis.from_url(get_settings().redis_url, decode_responses=True) as redis:
        try:
            await redis.ping()
        except (RedisError, OSError):
            pytest.skip("Redis is unavailable for gateway accounting integration")
        yield redis


@pytest_asyncio.fixture
async def settings_api(db_factory, gateway_redis, monkeypatch):
    monkeypatch.setenv("GRC_AI_DEMO", "true")
    app = FastAPI()
    app.state.redis = gateway_redis
    app.include_router(router, prefix="/api/v1")

    async def override_db():
        async with db_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


async def test_redis_budget_reservations_are_atomic_and_scoped(gateway_redis):
    org = uuid4()
    other_org = uuid4()
    budget = RedisBudget(gateway_redis)

    async def reserve(org_id):
        return await budget.reserve(
            org_id, tokens=60, cost_microusd=20, token_limit=120, cost_limit_microusd=25
        )

    concurrent = await asyncio.gather(reserve(org), reserve(org), return_exceptions=True)
    successful = [result for result in concurrent if not isinstance(result, BaseException)]
    assert len(successful) == 1
    assert any(isinstance(result, BudgetExceeded) for result in concurrent)
    await reserve(other_org)
    reservation = successful[0]

    # Settlement is idempotent and usage cannot leak across organizations.
    actual = TokenUsage(10, 5)
    await budget.settle(reservation, usage=actual, cost_microusd=5)
    await budget.settle(reservation, usage=actual, cost_microusd=5)
    usage = await budget.usage(org)
    assert usage.charged_tokens == 15
    assert usage.charged_cost_microusd == 5
    assert usage.provider_attempts == usage.provider_reported_attempts == 1
    assert (usage.provider_reported_input_tokens, usage.provider_reported_output_tokens) == (10, 5)
    other_usage = await budget.usage(other_org)
    assert other_usage.charged_tokens == 60
    assert other_usage.provider_reported_attempts == 0


async def test_owner_settings_are_tenant_scoped_and_audited(
    settings_api, db_factory, tenant_a, tenant_b
):
    default = await settings_api.get(f"{BASE}/settings", headers=tenant_a.headers())
    assert default.status_code == 200
    assert default.json()["policy"]["routes"]["assessment_proposal"]["primary"] == "mock"
    assert default.json()["available_providers"] == [
        {"id": "mock", "kind": "mock", "model": "grc-fixture-v1", "private": True}
    ]

    policy = {
        "private_only": True,
        "daily_token_limit": 90_000,
        "daily_cost_limit_microusd": 0,
        "routes": {"assessment_proposal": {"primary": "mock", "fallback": None}},
    }
    for role in ("analyst", "viewer"):
        refused = await settings_api.put(
            f"{BASE}/settings", json=policy, headers=tenant_a.headers(role)
        )
        assert refused.status_code == 403
        refused = await settings_api.get(f"{BASE}/usage", headers=tenant_a.headers(role))
        assert refused.status_code == 403

    updated = await settings_api.put(f"{BASE}/settings", json=policy, headers=tenant_a.headers())
    assert updated.status_code == 200
    assert updated.json()["policy"] == policy
    read_back = await settings_api.get(f"{BASE}/settings", headers=tenant_a.headers())
    assert read_back.json()["policy"] == policy
    other = await settings_api.get(f"{BASE}/settings", headers=tenant_b.headers())
    assert other.json()["policy"]["daily_token_limit"] == 150_000

    async with db_factory() as db:
        log = await db.scalar(
            select(AuditLog).where(
                AuditLog.org_id == tenant_a.org_id,
                AuditLog.action == "grc_ai.settings.update",
            )
        )
        assert log.user_id == tenant_a.users["owner"]
        assert log.metadata_ == {"private_only": True, "use_case_count": 1}


async def test_settings_reject_credentials_unknown_provider_excess_budget_and_large_body(
    settings_api, tenant_a
):
    path = f"{BASE}/settings"
    headers = tenant_a.headers()
    keys = await settings_api.put(path, json={"secret": "do-not-echo-fixture"}, headers=headers)
    assert keys.status_code == 422 and "do-not-echo-fixture" not in keys.text
    invalid_provider = await settings_api.put(
        path, json={"routes": {"assessment_proposal": {"primary": "unknown"}}}, headers=headers
    )
    assert invalid_provider.status_code == 422
    expensive = await settings_api.put(
        path, json={"daily_cost_limit_microusd": 5_000_001}, headers=headers
    )
    assert expensive.status_code == 422
    oversized = await settings_api.put(path, json={"irrelevant": "a" * 16_385}, headers=headers)
    assert oversized.status_code == 413


async def test_usage_api_does_not_expose_other_org_data(
    settings_api, gateway_redis, tenant_a, tenant_b
):
    budget = RedisBudget(gateway_redis)
    await budget.reserve(
        tenant_a.org_id,
        tokens=20,
        cost_microusd=7,
        token_limit=100,
        cost_limit_microusd=100,
    )
    own = await settings_api.get(f"{BASE}/usage", headers=tenant_a.headers())
    other = await settings_api.get(f"{BASE}/usage", headers=tenant_b.headers())
    assert own.status_code == other.status_code == 200
    assert own.json()["charged_tokens"] == 20
    assert own.json()["charged_cost_microusd"] == 7
    assert other.json()["charged_tokens"] == 0
    assert other.json()["charged_cost_microusd"] == 0
