"""Current GRC export uses persisted, authorized readiness data."""

import csv
from io import StringIO

import pytest

from .test_api_grc import _approve, _register, _submit
from .test_api_grc import catalog as catalog  # noqa: PLC0414 - shared fixture
from .test_api_grc import run as run  # noqa: PLC0414 - shared fixture

pytestmark = pytest.mark.asyncio


def rows(response):
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["cache-control"] == "no-store"
    return list(csv.DictReader(StringIO(response.text)))


async def test_export_tracks_review_and_supersession(api, run, tenant_a, tenant_b):
    client, _ = api
    path, controls = run
    author = tenant_a.headers("analyst")
    reviewer = tenant_a.headers("owner")

    assert (await client.get(f"{path}/export.csv", headers=tenant_b.headers())).status_code == 404
    initial = rows(await client.get(f"{path}/export.csv", headers=author))
    assert len(initial) == 3
    assert {item["effective_status"] for item in initial} == {"not_assessed"}
    assert {item["readiness_percent"] for item in initial} == {"0.0"}

    evidence = await _register(client, path, author)
    revision = evidence["current_revision"]["id"]
    conclusion = await _submit(client, path, controls["DEMO-01"], author, revision)
    await _approve(client, path, conclusion["id"], reviewer)
    approved = rows(await client.get(f"{path}/export.csv", headers=author))
    first = next(item for item in approved if item["control_code"] == "DEMO-01")
    assert first["effective_status"] == "compliant"
    assert first["evidence_revision_ids"] == revision
    assert first["review_decision"] == "approve"
    assert float(first["readiness_percent"]) == pytest.approx(100 / 3)

    superseded = await client.post(
        f"{path}/evidence/{evidence['id']}/revisions",
        headers=author,
        json={"source": "fixture://access-review-v2", "description": "New synthetic data"},
    )
    assert superseded.status_code == 201, superseded.text
    updated = rows(await client.get(f"{path}/export.csv", headers=author))
    first = next(item for item in updated if item["control_code"] == "DEMO-01")
    assert first["effective_status"] != "compliant"
    assert first["readiness_percent"] == "0.0"


async def test_export_escapes_spreadsheet_formula(api, catalog, tenant_a):
    client, _ = api
    version_id, _ = catalog
    response = await client.post(
        "/api/v1/grc/assessments",
        headers=tenant_a.headers(),
        json={"version_id": version_id, "title": '=HYPERLINK("https://example.test")'},
    )
    assert response.status_code == 201, response.text
    exported = rows(
        await client.get(
            f"/api/v1/grc/assessments/{response.json()['id']}/export.csv",
            headers=tenant_a.headers(),
        )
    )
    assert exported[0]["assessment_title"].startswith("'=HYPERLINK")
