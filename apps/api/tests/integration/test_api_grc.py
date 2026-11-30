"""Persisted GRC workflows and authorization through the FastAPI entry point."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
import pytest_asyncio

from orchestrasecai.persistence.tables.core import User, UserRole
from orchestrasecai.security.auth import hash_password

pytestmark = pytest.mark.asyncio
GRC = "/api/v1/grc"
METADATA = {
    "title": "Synthetic evidence",
    "source": "fixture://access-review",
    "description": "Development and test data",
}
APPROVAL = {"decision": "approve", "rationale": "Verified the fixture"}


def _response(response, status):
    assert response.status_code == status, response.text
    return response.json()


async def _login(client, db_factory, tenant, role):
    password = "local GRC integration password"
    async with db_factory() as db:
        user = await db.get(User, tenant.users[role])
        user.password_hash = hash_password(password)
        email = user.email
        await db.commit()

    login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {_response(login, 200)['access_token']}"}


async def _make_run(client, headers, version_id):
    response = await client.post(
        f"{GRC}/assessments",
        json={"version_id": version_id, "title": "Synthetic assessment"},
        headers=headers,
    )
    return _response(response, 201)


async def _register(client, path, headers):
    return _response(await client.post(f"{path}/evidence", json=METADATA, headers=headers), 201)


def _conclusion(*revision_ids, status="compliant"):
    return {
        "status": status,
        "rationale": "Reviewed the fixture",
        "evidence_revision_ids": list(revision_ids),
    }


async def _submit(client, path, control, headers, *revision_ids, status="compliant"):
    response = await client.post(
        f"{path}/controls/{control}/conclusions",
        json=_conclusion(*revision_ids, status=status),
        headers=headers,
    )
    return _response(response, 201)


async def _approve(client, path, conclusion, headers):
    response = await client.post(
        f"{path}/conclusions/{conclusion}/review", json=APPROVAL, headers=headers
    )
    return _response(response, 201)


@pytest_asyncio.fixture
async def catalog(api, tenant_a):
    client, _ = api
    headers = tenant_a.headers()
    page = _response(await client.get(f"{GRC}/frameworks", headers=headers), 200)
    framework = next(item for item in page["items"] if item["key"] == "demo-grc")
    assert framework["synthetic"] is True
    versions = _response(
        await client.get(f"{GRC}/frameworks/{framework['id']}/versions", headers=headers), 200
    )
    version = next(item for item in versions["items"] if item["version"] == "1")
    inventory = _response(
        await client.get(f"{GRC}/versions/{version['id']}/controls", headers=headers), 200
    )
    controls = {item["code"]: item["id"] for item in inventory["items"]}
    assert set(controls) == {"DEMO-01", "DEMO-02", "DEMO-03"}
    return version["id"], controls


@pytest_asyncio.fixture
async def run(api, tenant_a, catalog):
    client, _ = api
    version_id, controls = catalog
    assessment = await _make_run(client, tenant_a.headers("analyst"), version_id)
    assert assessment["version_id"] == version_id
    assert assessment["synthetic"] is True
    return f"{GRC}/assessments/{assessment['id']}", controls


async def test_grc_readiness_uses_persisted_reviews_and_complete_inventory(
    api, db_factory, tenant_a, catalog
):
    client, _ = api
    analyst = await _login(client, db_factory, tenant_a, "analyst")
    reviewer = await _login(client, db_factory, tenant_a, "owner")
    reader = tenant_a.headers("viewer")
    version_id, controls = catalog
    assessment = await _make_run(client, analyst, version_id)
    path = f"{GRC}/assessments/{assessment['id']}"
    empty = _response(await client.get(f"{path}/readiness", headers=reader), 200)
    assert empty["applicable"] == 3
    assert empty["readiness_percent"] == empty["coverage_percent"] == 0

    evidence = await _register(client, path, analyst)
    revision_id = evidence["current_revision"]["id"]
    conclusion = await _submit(client, path, controls["DEMO-01"], analyst, revision_id)
    assert conclusion["review"] is None
    pending = _response(await client.get(f"{path}/readiness", headers=reader), 200)
    assert pending == empty

    approved = await _approve(client, path, conclusion["id"], reviewer)
    assert approved["reviewed_by"] == str(tenant_a.users["owner"])
    result = _response(await client.get(f"{path}/readiness", headers=reader), 200)
    assert result["synthetic"] is True
    assert (result["applicable"], result["excluded"], result["validated"]) == (3, 0, 1)
    assert result["readiness_percent"] == pytest.approx(100 / 3)
    assert result["coverage_percent"] == pytest.approx(100 / 3)

    gaps = _response(await client.get(f"{path}/gaps", headers=reader), 200)
    assert {item["code"] for item in gaps["items"]} == {"DEMO-02", "DEMO-03"}
    paged = _response(await client.get(f"{path}/controls?limit=1&offset=1", headers=reader), 200)
    assert paged["total"] == 3 and len(paged["items"]) == 1
    assert (paged["limit"], paged["offset"]) == (1, 1)
    out_of_bounds = await client.get(f"{path}/controls?limit=101", headers=reader)
    assert out_of_bounds.status_code == 422

    replacement = _response(
        await client.post(
            f"{path}/evidence/{evidence['id']}/revisions",
            json={"source": "fixture://new-access-review", "description": "Updated test data"},
            headers=analyst,
        ),
        201,
    )
    assert replacement["current_revision"]["revision"] == 2
    revision_history = _response(
        await client.get(f"{path}/evidence/{evidence['id']}/revisions", headers=reader), 200
    )
    assert [item["revision"] for item in revision_history["items"]] == [2, 1]
    updated = _response(await client.get(f"{path}/readiness", headers=reader), 200)
    assert updated == empty
    inventory = _response(await client.get(f"{path}/controls", headers=reader), 200)["items"]
    control = next(item for item in inventory if item["id"] == controls["DEMO-01"])
    assert control["effective_status"] == "insufficient_evidence"
    assert control["conclusion"]["evidence_revision_ids"] == [revision_id]
    assert control["conclusion"]["review"]["id"] == approved["id"]


async def test_grc_tenant_isolation_across_resources(api, tenant_a, tenant_b, run, catalog):
    client, _ = api
    path, controls = run
    org_a, org_b = tenant_a.headers("analyst"), tenant_b.headers()
    evidence = await _register(client, path, org_a)
    revision_id = evidence["current_revision"]["id"]
    conclusion = await _submit(client, path, controls["DEMO-01"], org_a, revision_id)
    other_run = await _make_run(client, org_b, catalog[0])
    other_path = f"{GRC}/assessments/{other_run['id']}"

    for suffix in ("controls", "evidence", "readiness", "gaps", "history", "remediations"):
        response = await client.get(f"{path}/{suffix}", headers=org_b)
        assert response.status_code == 404, response.text

    writes = [
        (f"{path}/evidence", METADATA),
        (
            f"{path}/evidence/{evidence['id']}/revisions",
            {"source": METADATA["source"], "description": "Cross-tenant attempt"},
        ),
        (f"{path}/controls/{controls['DEMO-01']}/conclusions", _conclusion(revision_id)),
        (f"{path}/conclusions/{conclusion['id']}/review", APPROVAL),
        (f"{path}/remediations", {"control_id": controls["DEMO-01"], "title": "Unauthorized"}),
        (f"{other_path}/controls/{controls['DEMO-01']}/conclusions", _conclusion(revision_id)),
    ]
    for url, body in writes:
        response = await client.post(url, json=body, headers=org_b)
        assert response.status_code == 404, response.text

    same_tenant_other_run = await _make_run(client, org_a, catalog[0])
    wrong_run = await client.post(
        f"{GRC}/assessments/{same_tenant_other_run['id']}/controls/{controls['DEMO-01']}/conclusions",
        json=_conclusion(revision_id),
        headers=org_a,
    )
    assert wrong_run.status_code == 404

    foreign_revisions = await client.get(
        f"{path}/evidence/{evidence['id']}/revisions", headers=org_b
    )
    assert foreign_revisions.status_code == 404
    forbidden_evidence = await client.post(
        f"{path}/evidence", json=METADATA, headers=tenant_a.headers("viewer")
    )
    assert forbidden_evidence.status_code == 403

    visible = _response(await client.get(f"{GRC}/assessments", headers=org_b), 200)
    assert [item["id"] for item in visible["items"]] == [other_run["id"]]


async def test_grc_review_requires_explicit_authority_and_a_different_actor(
    api, db_factory, tenant_a, run
):
    client, _ = api
    path, controls = run
    owner = tenant_a.headers()
    analyst = tenant_a.headers("analyst")
    viewer = tenant_a.headers("viewer")
    async with db_factory() as db:
        admin = User(
            org_id=tenant_a.org_id,
            email=f"admin-{uuid4().hex}@example.test",
            role=UserRole.admin,
            password_hash="unused",
            is_active=True,
        )
        db.add(admin)
        await db.flush()
        tenant_a.users["admin"] = admin.id
        await db.commit()

    evidence = await _register(client, path, analyst)
    revision_id = evidence["current_revision"]["id"]
    conclusion = await _submit(client, path, controls["DEMO-01"], analyst, revision_id)
    review_path = f"{path}/conclusions/{conclusion['id']}/review"
    for headers in (analyst, viewer, tenant_a.headers("admin")):
        response = await client.post(review_path, json=APPROVAL, headers=headers)
        assert response.status_code == 403, response.text

    self_submission = await _submit(client, path, controls["DEMO-02"], owner, revision_id)
    self_review = await client.post(
        f"{path}/conclusions/{self_submission['id']}/review", json=APPROVAL, headers=owner
    )
    assert self_review.status_code == 403
    forbidden_history = await client.get(f"{path}/history", headers=viewer)
    assert forbidden_history.status_code == 403
    inventory = _response(await client.get(f"{path}/controls", headers=viewer), 200)
    assert all(
        row["conclusion"] is None or row["conclusion"]["review"] is None
        for row in inventory["items"]
    )

    forged_reviewer = await client.post(
        review_path, json={**APPROVAL, "reviewed_by": str(tenant_a.users["analyst"])}, headers=owner
    )
    assert forged_reviewer.status_code == 422
    await _approve(client, path, conclusion["id"], owner)
    history = _response(await client.get(f"{path}/history", headers=owner), 200)
    reviewed = [item for item in history["items"] if item["review"] is not None]
    assert [item["id"] for item in reviewed] == [conclusion["id"]]


async def test_grc_rejects_invalid_references_duplicate_evidence_and_forged_authority(
    api, tenant_a, run, catalog
):
    client, _ = api
    path, controls = run
    analyst = tenant_a.headers("analyst")
    version_id, _ = catalog
    random_id = str(uuid4())
    unauthenticated = await client.get(f"{GRC}/frameworks")
    assert unauthenticated.status_code == 401
    schema = _response(await client.get("/api/v1/openapi.json"), 200)
    assert "get" in schema["paths"][f"{GRC}/assessments/{{assessment_id}}/readiness"]
    create = {"version_id": random_id, "title": "Invalid framework"}
    invalid_version = await client.post(f"{GRC}/assessments", json=create, headers=analyst)
    assert invalid_version.status_code == 404
    create.update(version_id=version_id, org_id=random_id)
    forged_tenant = await client.post(f"{GRC}/assessments", json=create, headers=analyst)
    assert forged_tenant.status_code == 422

    evidence = await _register(client, path, analyst)
    revision_id = evidence["current_revision"]["id"]
    unknown_control = await client.post(
        f"{path}/controls/{random_id}/conclusions", json=_conclusion(revision_id), headers=analyst
    )
    assert unknown_control.status_code == 404
    conclusion_path = f"{path}/controls/{controls['DEMO-01']}/conclusions"
    cases = [
        (_conclusion(revision_id, revision_id), 422),
        (_conclusion(random_id), 404),
        (_conclusion(), 422),
        ({**_conclusion(revision_id), "approved": True, "evidence_current": True}, 422),
    ]
    for body, status in cases:
        response = await client.post(conclusion_path, json=body, headers=analyst)
        assert response.status_code == status, response.text

    expiry = await client.post(
        f"{path}/evidence",
        json={**METADATA, "expires_at": "2099-01-01T00:00:00Z"},
        headers=analyst,
    )
    assert expiry.status_code == 422
    oversized = await client.post(
        f"{path}/evidence", json={**METADATA, "description": "x" * 4001}, headers=analyst
    )
    assert oversized.status_code == 422
    readiness = _response(await client.get(f"{path}/readiness", headers=analyst), 200)
    assert readiness["validated"] == 0


async def test_grc_run_pins_edition_when_a_later_version_reuses_a_control(
    api, db_factory, tenant_a, run, catalog
):
    from orchestrasecai.persistence.tables.grc import GrcControl, GrcFrameworkVersion

    client, _ = api
    path, controls = run
    analyst = tenant_a.headers("analyst")

    async with db_factory() as db:
        baseline = await db.get(GrcFrameworkVersion, UUID(catalog[0]))
        later = GrcFrameworkVersion(
            framework_id=baseline.framework_id,
            version=f"test-{uuid4().hex}",
            source="fixture://catalog",
        )
        db.add(later)
        await db.flush()
        other_control = GrcControl(
            version_id=later.id, code="DEMO-01", title="Next edition", description="Test fixture"
        )
        db.add(other_control)
        await db.flush()
        later.published_at = datetime.now(UTC)
        await db.commit()

    revision = (await _register(client, path, analyst))["current_revision"]["id"]
    wrong_edition = await client.post(
        f"{path}/controls/{other_control.id}/conclusions",
        json=_conclusion(revision),
        headers=analyst,
    )
    assert wrong_edition.status_code == 404
    accepted = await _submit(client, path, controls["DEMO-01"], analyst, revision)
    assert accepted["control_id"] == controls["DEMO-01"]

    baseline_readiness = _response(await client.get(f"{path}/readiness", headers=analyst), 200)
    assert baseline_readiness["applicable"] == 3
    next_run = await _make_run(client, analyst, str(later.id))
    next_readiness = _response(
        await client.get(f"{GRC}/assessments/{next_run['id']}/readiness", headers=analyst), 200
    )
    assert next_readiness["applicable"] == 1


async def test_grc_rejects_reviews_and_new_links_to_superseded_evidence(api, tenant_a, run):
    client, _ = api
    path, controls = run
    analyst, owner = tenant_a.headers("analyst"), tenant_a.headers()
    evidence = await _register(client, path, analyst)
    revision_id = evidence["current_revision"]["id"]
    conclusion = await _submit(client, path, controls["DEMO-01"], analyst, revision_id)
    _response(
        await client.post(
            f"{path}/evidence/{evidence['id']}/revisions",
            json={"source": "fixture://revision-2", "description": "Updated"},
            headers=analyst,
        ),
        201,
    )
    old_approval = await client.post(
        f"{path}/conclusions/{conclusion['id']}/review", json=APPROVAL, headers=owner
    )
    assert old_approval.status_code == 409, old_approval.text
    old_mapping = await client.post(
        f"{path}/controls/{controls['DEMO-02']}/conclusions",
        json=_conclusion(revision_id),
        headers=analyst,
    )
    assert old_mapping.status_code == 409, old_mapping.text


async def test_grc_expiry_recalculates_readiness_and_blocks_pending_review(
    api, tenant_a, run, monkeypatch
):
    from orchestrasecai.api.services import grc as grc_service
    from orchestrasecai.api.v1 import grc as grc_router

    client, _ = api
    path, controls = run
    analyst, owner = tenant_a.headers("analyst"), tenant_a.headers()
    evidence = await _register(client, path, analyst)
    revision = evidence["current_revision"]
    approved = await _submit(client, path, controls["DEMO-01"], analyst, revision["id"])
    pending = await _submit(client, path, controls["DEMO-02"], analyst, revision["id"])
    await _approve(client, path, approved["id"], owner)
    before = _response(await client.get(f"{path}/readiness", headers=owner), 200)
    assert before["validated"] == 1

    async def after_expiry(_db):
        return datetime.fromisoformat(revision["expires_at"]) + timedelta(seconds=1)

    monkeypatch.setattr(grc_service, "database_now", after_expiry)
    monkeypatch.setattr(grc_router, "database_now", after_expiry)
    expired = _response(await client.get(f"{path}/readiness", headers=owner), 200)
    assert expired["validated"] == 0
    assert expired["readiness_percent"] == expired["coverage_percent"] == 0
    denied = await client.post(
        f"{path}/conclusions/{pending['id']}/review", json=APPROVAL, headers=owner
    )
    assert denied.status_code == 409, denied.text


async def test_grc_concurrent_reviews_allow_only_one_terminal_decision(api, tenant_a, run):
    client, _ = api
    path, controls = run
    analyst, owner = tenant_a.headers("analyst"), tenant_a.headers()
    pending = await _submit(client, path, controls["DEMO-01"], analyst, status="not_applicable")
    endpoint = f"{path}/conclusions/{pending['id']}/review"
    responses = await asyncio.gather(
        client.post(endpoint, json=APPROVAL, headers=owner),
        client.post(endpoint, json=APPROVAL, headers=owner),
    )
    assert sorted(response.status_code for response in responses) == [201, 409], [
        response.text for response in responses
    ]
    result = _response(await client.get(f"{path}/readiness", headers=owner), 200)
    assert (result["applicable"], result["excluded"], result["validated"]) == (2, 1, 0)
    sequential_duplicate = await client.post(endpoint, json=APPROVAL, headers=owner)
    assert sequential_duplicate.status_code == 409
    for code in ("DEMO-02", "DEMO-03"):
        excluded = await _submit(client, path, controls[code], analyst, status="not_applicable")
        await _approve(client, path, excluded["id"], owner)
    result = _response(await client.get(f"{path}/readiness", headers=owner), 200)
    assert (result["applicable"], result["excluded"], result["validated"]) == (0, 3, 0)
    assert result["readiness_percent"] is result["coverage_percent"] is None


async def test_grc_remediation_is_scoped_and_updates_through_api(api, tenant_a, tenant_b, run):
    client, _ = api
    path, controls = run
    analyst, viewer = tenant_a.headers("analyst"), tenant_a.headers("viewer")
    body = {"control_id": controls["DEMO-02"], "title": "Review demo MFA policy"}
    created = _response(await client.post(f"{path}/remediations", json=body, headers=analyst), 201)
    assert created["status"] == "open"
    endpoint = f"{path}/remediations/{created['id']}"
    status = {"status": "done"}
    for headers, expected in ((viewer, 403), (tenant_b.headers(), 404)):
        response = await client.patch(endpoint, json=status, headers=headers)
        assert response.status_code == expected
    done = _response(await client.patch(endpoint, json=status, headers=analyst), 200)
    assert done["status"] == "done"
    page = _response(await client.get(f"{path}/remediations", headers=viewer), 200)
    assert [(item["id"], item["status"]) for item in page["items"]] == [(created["id"], "done")]


async def test_grc_pending_or_rejected_resubmission_does_not_inherit_approval(api, tenant_a, run):
    client, _ = api
    path, controls = run
    author = tenant_a.headers("analyst")
    reviewer = tenant_a.headers("owner")
    evidence = await _register(client, path, author)
    revision_id = evidence["current_revision"]["id"]

    initial = await _submit(client, path, controls["DEMO-01"], author, revision_id)
    await _approve(client, path, initial["id"], reviewer)
    baseline = _response(await client.get(f"{path}/readiness", headers=reviewer), 200)
    assert baseline["validated"] == 1

    replacement = await _submit(
        client, path, controls["DEMO-01"], author, revision_id, status="partially_compliant"
    )
    pending = _response(await client.get(f"{path}/readiness", headers=reviewer), 200)
    assert pending["validated"] == 0
    rejected = _response(
        await client.post(
            f"{path}/conclusions/{replacement['id']}/review",
            json={"decision": "reject", "rationale": "Submit a stronger rationale"},
            headers=reviewer,
        ),
        201,
    )
    assert rejected["decision"] == "reject"
    result = _response(await client.get(f"{path}/readiness", headers=reviewer), 200)
    assert result == pending
    history = _response(await client.get(f"{path}/history", headers=reviewer), 200)
    assert {item["revision"]: item["review"]["decision"] for item in history["items"]} == {
        1: "approve",
        2: "reject",
    }
