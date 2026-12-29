"""Tenant, approval, version and history boundaries for the risk register."""

from datetime import UTC, datetime, timedelta

import pytest

from .test_api_grc import _make_run
from .test_api_grc import catalog as catalog  # noqa: PLC0414 - register shared fixture
from .test_vulnerability_imports import _target

pytestmark = pytest.mark.asyncio
PATH = "/api/v1/grc/risks"


async def test_risk_scores_acceptance_and_tenant_boundary(
    api, db_factory, tenant_a, tenant_b, catalog
):
    client, _ = api
    version_id, _ = catalog
    assessment = await _make_run(client, tenant_a.headers(), version_id)
    asset_id = await _target(db_factory, tenant_a)
    body = {
        "title": "Synthetic access risk",
        "description": "Test record only",
        "owner_id": str(tenant_a.users["analyst"]),
        "asset_id": str(asset_id),
        "assessment_id": assessment["id"],
        "likelihood": 4,
        "impact": 5,
        "residual_likelihood": 2,
        "residual_impact": 3,
        "treatment": "Review synthetic access list",
    }
    created = await client.post(PATH, headers=tenant_a.headers("analyst"), json=body)
    assert created.status_code == 201, created.text
    risk = created.json()
    assert risk["inherent_score"] == 20 and risk["residual_score"] == 6
    assert risk["asset_id"] == str(asset_id) and risk["assessment_id"] == assessment["id"]
    assert risk["version"] == 1 and risk["acceptance_current"] is False
    route = f"{PATH}/{risk['id']}"
    assert (await client.get(route, headers=tenant_b.headers())).status_code == 404
    assert (await client.get(route, headers=tenant_a.headers("viewer"))).status_code == 200
    assert (
        await client.post(PATH, headers=tenant_a.headers("viewer"), json=body)
    ).status_code == 403
    assert (
        await client.post(
            PATH,
            headers=tenant_a.headers(),
            json={**body, "owner_id": str(tenant_b.users["owner"])},
        )
    ).status_code == 404

    foreign_asset = await _target(db_factory, tenant_b)
    assert (
        await client.post(
            PATH, headers=tenant_a.headers(), json={**body, "asset_id": str(foreign_asset)}
        )
    ).status_code == 404

    decision = {
        "expected_version": 1,
        "rationale": "Synthetic owner review",
        "expires_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
    }
    assert (
        await client.post(f"{route}/acceptance", headers=tenant_a.headers("analyst"), json=decision)
    ).status_code == 403
    accepted = await client.post(f"{route}/acceptance", headers=tenant_a.headers(), json=decision)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["acceptance_current"] is True
    assert accepted.json()["accepted_by"] == str(tenant_a.users["owner"])
    assert (
        await client.post(f"{route}/acceptance", headers=tenant_a.headers(), json=decision)
    ).status_code == 409

    updated = await client.put(
        route,
        headers=tenant_a.headers("analyst"),
        json={**body, "expected_version": 2, "treatment": "Reassess"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["version"] == 3 and updated.json()["acceptance_current"] is False
    assert updated.json()["accepted_by"] is None
    history = await client.get(f"{route}/history", headers=tenant_a.headers("owner"))
    assert history.status_code == 200, history.text
    assert [(event["version"], event["action"]) for event in history.json()] == [
        (1, "created"),
        (2, "accepted"),
        (3, "updated"),
    ]
    assert history.json()[1]["snapshot"]["accepted_by"] == str(tenant_a.users["owner"])
    assert history.json()[2]["snapshot"]["accepted_by"] is None
    assert (
        await client.get(f"{route}/history", headers=tenant_a.headers("viewer"))
    ).status_code == 403
    assert (await client.get(f"{route}/history", headers=tenant_b.headers())).status_code == 404
    listed = await client.get(PATH, headers=tenant_a.headers("viewer"))
    assert listed.status_code == 200 and any(item["id"] == risk["id"] for item in listed.json())
    page = await client.get(f"{route}/history?offset=1&limit=1", headers=tenant_a.headers())
    assert page.json() == history.json()[1:2]
    for params in ("limit=101", "offset=-1", "limit=0"):
        response = await client.get(f"{route}/history?{params}", headers=tenant_a.headers())
        assert response.status_code == 422
