"""Catalog ingestion, independent approval, version immutability, and tenant isolation."""

from uuid import uuid4

import pytest
from sqlalchemy import select

from orchestrasecai.persistence.tables.grc import GrcFrameworkVersion

pytestmark = pytest.mark.asyncio
BASE = "/api/v1/grc/catalog"


def document(key: str, version: str, *, title: str = "Access policy") -> dict:
    return {
        "synthetic": True,
        "framework_key": key,
        "framework_name": "Synthetic policy",
        "version": version,
        "source": "fixture://synthetic-policy",
        "controls": [
            {
                "code": "A-1",
                "title": title,
                "description": "Synthetic access policy control",
                "applicability": "Synthetic organizations",
                "evidence_requirements": ["Access policy"],
                "references": [{"page": 1, "section": "Access"}],
            }
        ],
    }


async def test_tenant_scoped_catalog_publication_and_comparison(
    api, db_factory, tenant_a, tenant_b
):
    client, _ = api
    key = f"synthetic-{uuid4().hex[:10]}"
    analyst = tenant_a.headers("analyst")
    owner = tenant_a.headers()
    outsider = tenant_b.headers()
    viewer = tenant_a.headers("viewer")
    first = await client.post(f"{BASE}/drafts", headers=analyst, json=document(key, "v1"))
    assert first.status_code == 201, first.text
    draft = first.json()
    assert draft["document"]["controls"][0]["references"][0]["page"] == 1
    assert draft["published_version_id"] is None
    path = f"{BASE}/drafts/{draft['id']}"
    assert (await client.get(path, headers=outsider)).status_code == 404
    assert (await client.get(path, headers=viewer)).status_code == 403
    assert (
        await client.post(f"{BASE}/drafts", headers=viewer, json=document(key, "v2"))
    ).status_code == 403
    assert (await client.get(f"{BASE}/drafts", headers=outsider)).json()["total"] == 0
    assert (
        await client.post(
            path + "/publish", headers=analyst, json={"expected_sha256": draft["sha256"]}
        )
    ).status_code == 403
    assert (
        await client.post(path + "/publish", headers=owner, json={"expected_sha256": "0" * 64})
    ).status_code == 409
    approved = await client.post(
        path + "/publish", headers=owner, json={"expected_sha256": draft["sha256"]}
    )
    assert approved.status_code == 201, approved.text
    version_id = approved.json()["version_id"]
    assert approved.json()["sha256"] == draft["sha256"]
    assert (
        await client.post(
            path + "/publish", headers=owner, json={"expected_sha256": draft["sha256"]}
        )
    ).status_code == 409
    published = await client.get(f"{BASE}/versions/{version_id}", headers=analyst)
    assert published.status_code == 200
    assert published.json()["document"] == approved.json()["document"]
    assert (await client.get(f"{BASE}/versions/{version_id}", headers=outsider)).status_code == 404
    controls = await client.get(f"/api/v1/grc/versions/{version_id}/controls", headers=viewer)
    assert controls.status_code == 200, controls.text
    assert [item["code"] for item in controls.json()["items"]] == ["A-1"]
    assert (
        await client.get(f"/api/v1/grc/versions/{version_id}/controls", headers=outsider)
    ).status_code == 404
    with_version = (await client.get(path, headers=analyst)).json()
    assert with_version["published_version_id"] == version_id

    changed = await client.post(
        f"{BASE}/drafts", headers=analyst, json=document(key, "v2", title="Updated policy")
    )
    assert changed.status_code == 201, changed.text
    comparison = await client.get(
        f"{BASE}/drafts/{changed.json()['id']}/compare/{version_id}", headers=analyst
    )
    assert comparison.status_code == 200, comparison.text
    assert comparison.json()["changed"] == ["A-1"]
    assert comparison.json()["added"] == []
    assert comparison.json()["removed"] == []
    second = await client.post(
        f"{BASE}/drafts/{changed.json()['id']}/publish",
        headers=owner,
        json={"expected_sha256": changed.json()["sha256"]},
    )
    assert second.status_code == 201, second.text
    assert second.json()["version_id"] != version_id
    async with db_factory() as db:
        version = await db.scalar(
            select(GrcFrameworkVersion).where(GrcFrameworkVersion.id == version_id)
        )
        assert version.published_at is not None


async def test_catalog_validation_and_independent_owner(api, tenant_a):
    client, _ = api
    key = f"synthetic-{uuid4().hex[:10]}"
    owner = tenant_a.headers()
    body = document(key, "v1")
    body["synthetic"] = False
    assert (await client.post(f"{BASE}/drafts", headers=owner, json=body)).status_code == 422
    body = document(key, "v1")
    body["controls"][0]["parent_code"] = "missing"
    assert (await client.post(f"{BASE}/drafts", headers=owner, json=body)).status_code == 422
    own = await client.post(f"{BASE}/drafts", headers=owner, json=document(key, "v1"))
    assert own.status_code == 201, own.text
    denied = await client.post(
        f"{BASE}/drafts/{own.json()['id']}/publish",
        headers=owner,
        json={"expected_sha256": own.json()["sha256"]},
    )
    assert denied.status_code == 409
