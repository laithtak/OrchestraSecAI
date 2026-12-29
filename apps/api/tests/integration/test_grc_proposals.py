"""Cited proposals remain advisory and bounded to live tenant evidence."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from orchestrasecai.api.v1 import grc_proposals
from orchestrasecai.persistence.tables.grc import GrcConclusion
from orchestrasecai.persistence.tables.grc_artifact import GrcArtifact, GrcArtifactChunk
from orchestrasecai.persistence.tables.grc_proposal import GrcProposal
from orchestrasecai.workers.tasks import grc_proposals as proposal_worker
from orchestrasecai.workers.tasks.grc_proposals import (
    reconcile_grc_proposal_jobs_task,
    run_grc_proposal_task,
)

pytestmark = pytest.mark.asyncio
BASE = "/api/v1/grc"


async def test_proposal_citations_are_current_scoped_and_never_approve(
    api, db_factory, tenant_a, tenant_b, monkeypatch
):
    monkeypatch.setattr(proposal_worker, "async_session_factory", db_factory)
    client, _ = api
    author = tenant_a.headers("analyst")
    framework = (await client.get(f"{BASE}/frameworks", headers=author)).json()["items"][0]
    version = (
        await client.get(f"{BASE}/frameworks/{framework['id']}/versions", headers=author)
    ).json()["items"][0]["id"]
    assessment = await client.post(
        f"{BASE}/assessments",
        headers=author,
        json={"title": "Proposal fixture", "version_id": version},
    )
    assert assessment.status_code == 201, assessment.text
    path = f"{BASE}/assessments/{assessment.json()['id']}"
    control = (await client.get(f"{path}/controls", headers=author)).json()["items"][0]
    evidence = await client.post(
        f"{path}/evidence",
        headers=author,
        json={"title": "Access review", "source": "fixture", "description": "Synthetic"},
    )
    assert evidence.status_code == 201, evidence.text
    artifact_id = uuid4()
    revision_id = UUID(evidence.json()["current_revision"]["id"])
    async with db_factory() as db:
        db.add(
            GrcArtifact(
                id=artifact_id,
                org_id=tenant_a.org_id,
                assessment_id=UUID(assessment.json()["id"]),
                evidence_id=UUID(evidence.json()["id"]),
                evidence_revision_id=revision_id,
                filename="synthetic.txt",
                media_type="text/plain",
                size_bytes=12,
                sha256=sha256(b"synthetic").hexdigest(),
                classification="restricted",
                status="ready",
                attempts=1,
                purge_after=datetime.now(UTC) + timedelta(days=365),
            )
        )
        db.add(
            GrcArtifactChunk(
                artifact_id=artifact_id,
                org_id=tenant_a.org_id,
                assessment_id=UUID(assessment.json()["id"]),
                ordinal=0,
                page=None,
                section="Access review",
                content="Quarterly access review completed.",
            )
        )
        await db.commit()

    class FakeGateway:
        output_artifact = artifact_id

        async def generate(self, **kwargs):
            assert kwargs["classification"].value == "restricted"
            assert kwargs["use_case"] == "assessment_proposal"
            assert str(artifact_id) in kwargs["user"]
            output = grc_proposals.ModelProposal.model_validate(
                {
                    "recommendation": "needs_review",
                    "rationale": "Confirm access review with an authorized person.",
                    "missing_evidence": ["Reviewer confirmation"],
                    "contradictory_evidence": ["Prior review was incomplete"],
                    "uncertainty": "The assessment remains advisory.",
                    "citations": [{"artifact_id": self.output_artifact, "ordinal": 0}],
                }
            )
            return SimpleNamespace(
                output=output,
                provider_id="synthetic",
                model="fixture-v1",
                prompt_version="grc-cited-proposal-v2",
                synthetic=True,
            )

    fake = FakeGateway()
    monkeypatch.setattr(grc_proposals, "proposal_gateway", lambda _request: fake)
    proposal_path = f"{path}/controls/{control['id']}/proposals"
    response = await client.post(proposal_path, headers=author, json={"query": "access review"})
    assert response.status_code == 201, response.text
    proposal = response.json()
    assert proposal["current"] is True
    assert proposal["citations"][0]["artifact_id"] == str(artifact_id)
    assert proposal["citations"][0]["evidence_revision_id"] == str(revision_id)
    assert proposal["synthetic"] is True
    assert proposal["status"] == "succeeded"
    assert proposal["missing_evidence"] == ["Reviewer confirmation"]
    assert proposal["contradictory_evidence"] == ["Prior review was incomplete"]
    assert proposal["uncertainty"] == "The assessment remains advisory."
    async with db_factory() as db:
        assert await db.scalar(select(GrcProposal.id).where(GrcProposal.id == UUID(proposal["id"])))
        assert (
            await db.scalar(
                select(GrcConclusion.id).where(
                    GrcConclusion.assessment_id == UUID(assessment.json()["id"])
                )
            )
            is None
        )

    own = await client.get(f"{path}/proposals/{proposal['id']}", headers=author)
    assert own.status_code == 200

    class FakePool:
        async def enqueue_job(self, *_args, **_kwargs):
            return None

        async def aclose(self):
            return None

    async def fake_pool(*_args):
        return FakePool()

    monkeypatch.setattr(grc_proposals, "create_pool", fake_pool)
    monkeypatch.setattr(proposal_worker, "Gateway", lambda *_args: fake)
    monkeypatch.setattr(proposal_worker, "load_deployment_policy", lambda: None)
    queued = await client.post(
        f"{path}/controls/{control['id']}/proposal-jobs",
        headers=author,
        json={"query": "access review"},
    )
    assert queued.status_code == 202, queued.text
    queued_id = queued.json()["id"]
    assert await run_grc_proposal_task({"redis": object()}, queued_id) is True
    completed = await client.get(f"{path}/proposal-jobs/{queued_id}", headers=author)
    assert completed.json()["status"] == "succeeded"
    assert (await client.get(f"{path}/proposals/{queued_id}", headers=author)).status_code == 200
    async with db_factory() as db:
        older = await db.get(GrcProposal, UUID(proposal["id"]))
        historical_id = uuid4()
        db.add(
            GrcProposal(
                id=historical_id,
                org_id=older.org_id,
                assessment_id=older.assessment_id,
                version_id=older.version_id,
                control_id=older.control_id,
                requested_by=older.requested_by,
                query=older.query,
                status="succeeded",
                finished_at=datetime.now(UTC),
                provider_id=older.provider_id,
                model=older.model,
                prompt_version="grc-cited-proposal-v1",
                result={
                    key: value
                    for key, value in older.result.items()
                    if key
                    not in {
                        "missing_evidence",
                        "contradictory_evidence",
                        "uncertainty",
                    }
                },
            )
        )
        await db.commit()
    historical = await client.get(f"{path}/proposals/{historical_id}", headers=author)
    assert historical.status_code == 200
    assert historical.json()["missing_evidence"] == []
    assert historical.json()["contradictory_evidence"] == []
    assert historical.json()["uncertainty"] is None
    listing = await client.get(f"{path}/proposals", headers=author)
    assert listing.status_code == 200
    assert proposal["id"] in {item["id"] for item in listing.json()}
    other = await client.get(f"{path}/proposals/{proposal['id']}", headers=tenant_b.headers())
    assert other.status_code == 404
    assert (await client.get(f"{path}/proposals", headers=tenant_b.headers())).status_code == 404
    assert (
        await client.post(
            proposal_path, headers=tenant_a.headers("viewer"), json={"query": "access review"}
        )
    ).status_code == 403

    fake.output_artifact = uuid4()
    fabricated = await client.post(proposal_path, headers=author, json={"query": "access review"})
    assert fabricated.status_code == 422
    fake.output_artifact = artifact_id
    supersede = await client.post(
        f"{path}/evidence/{evidence.json()['id']}/revisions",
        headers=author,
        json={"source": "fixture", "description": "New evidence"},
    )
    assert supersede.status_code == 201, supersede.text
    stale = await client.get(f"{path}/proposals/{proposal['id']}", headers=author)
    assert stale.status_code == 200
    assert stale.json()["current"] is False
    no_current = await client.post(proposal_path, headers=author, json={"query": "access review"})
    assert no_current.status_code == 409


async def test_queued_proposal_is_tenant_scoped_and_cancelled_before_execution(
    api,
    db_factory,
    tenant_a,
    tenant_b,
    monkeypatch,
):
    monkeypatch.setattr(proposal_worker, "async_session_factory", db_factory)
    client, _ = api
    author = tenant_a.headers("analyst")
    framework = (await client.get(f"{BASE}/frameworks", headers=author)).json()["items"][0]
    version = (
        await client.get(f"{BASE}/frameworks/{framework['id']}/versions", headers=author)
    ).json()["items"][0]["id"]
    assessment = (
        await client.post(
            f"{BASE}/assessments",
            headers=author,
            json={"title": "Queued proposal fixture", "version_id": version},
        )
    ).json()
    path = f"{BASE}/assessments/{assessment['id']}"
    control = (await client.get(f"{path}/controls", headers=author)).json()["items"][0]

    class FakePool:
        async def enqueue_job(self, *args, **kwargs):
            assert args[0] == "run_grc_proposal_task"

        async def aclose(self):
            pass

    async def fake_pool(*_args):
        return FakePool()

    monkeypatch.setattr(grc_proposals, "create_pool", fake_pool)
    route = f"{path}/controls/{control['id']}/proposal-jobs"
    assert (
        await client.post(
            route, headers=tenant_a.headers("viewer"), json={"query": "access review"}
        )
    ).status_code == 403
    created = await client.post(route, headers=author, json={"query": "access review"})
    assert created.status_code == 202, created.text
    job = created.json()
    assert job["status"] == "queued" and job["attempts"] == 0
    job_path = f"{path}/proposal-jobs/{job['id']}"
    assert (await client.get(job_path, headers=tenant_b.headers())).status_code == 404
    assert (await client.post(f"{job_path}/cancel", headers=tenant_b.headers())).status_code == 404
    cancelled = await client.post(f"{job_path}/cancel", headers=author)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert (await client.post(f"{job_path}/cancel", headers=author)).status_code == 409
    assert await run_grc_proposal_task({"redis": object()}, job["id"]) is False

    retryable = await client.post(route, headers=author, json={"query": "missing evidence"})
    assert retryable.status_code == 202
    retry_id = retryable.json()["id"]
    assert await run_grc_proposal_task({"redis": object()}, retry_id) is False
    first = (await client.get(f"{path}/proposal-jobs/{retry_id}", headers=author)).json()
    assert first["status"] == "queued" and first["attempts"] == 1

    class FakeRedis:
        async def enqueue_job(self, name, proposal_id, **kwargs):
            assert name == "run_grc_proposal_task"
            assert proposal_id == retry_id
            assert kwargs["_job_id"].endswith(":2")

    assert await reconcile_grc_proposal_jobs_task({"redis": FakeRedis()}) >= 1
    assert await run_grc_proposal_task({"redis": object()}, retry_id) is False
    second = (await client.get(f"{path}/proposal-jobs/{retry_id}", headers=author)).json()
    assert second["status"] == "failed" and second["attempts"] == 2
