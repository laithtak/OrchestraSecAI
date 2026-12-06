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

pytestmark = pytest.mark.asyncio
BASE = "/api/v1/grc"


async def test_proposal_citations_are_current_scoped_and_never_approve(
    api, db_factory, tenant_a, tenant_b, monkeypatch
):
    client, _ = api
    author = tenant_a.headers("analyst")
    framework = (await client.get(f"{BASE}/frameworks", headers=author)).json()["items"][0]
    version = (await client.get(
        f"{BASE}/frameworks/{framework['id']}/versions", headers=author
    )).json()["items"][0]["id"]
    assessment = await client.post(
        f"{BASE}/assessments", headers=author,
        json={"title": "Proposal fixture", "version_id": version},
    )
    assert assessment.status_code == 201, assessment.text
    path = f"{BASE}/assessments/{assessment.json()['id']}"
    control = (await client.get(f"{path}/controls", headers=author)).json()["items"][0]
    evidence = await client.post(
        f"{path}/evidence", headers=author,
        json={"title": "Access review", "source": "fixture", "description": "Synthetic"},
    )
    assert evidence.status_code == 201, evidence.text
    artifact_id = uuid4()
    revision_id = UUID(evidence.json()["current_revision"]["id"])
    async with db_factory() as db:
        db.add(GrcArtifact(
            id=artifact_id, org_id=tenant_a.org_id,
            assessment_id=UUID(assessment.json()["id"]),
            evidence_id=UUID(evidence.json()["id"]),
            evidence_revision_id=revision_id, filename="synthetic.txt",
            media_type="text/plain", size_bytes=12,
            sha256=sha256(b"synthetic").hexdigest(), classification="restricted",
            status="ready", attempts=1,
            purge_after=datetime.now(UTC) + timedelta(days=365),
        ))
        db.add(GrcArtifactChunk(
            artifact_id=artifact_id, org_id=tenant_a.org_id,
            assessment_id=UUID(assessment.json()["id"]), ordinal=0,
            page=None, section="Access review", content="Quarterly access review completed.",
        ))
        await db.commit()

    class FakeGateway:
        output_artifact = artifact_id

        async def generate(self, **kwargs):
            assert kwargs["classification"].value == "restricted"
            assert kwargs["use_case"] == "assessment_proposal"
            assert str(artifact_id) in kwargs["user"]
            output = grc_proposals.ModelProposal.model_validate({
                "recommendation": "needs_review",
                "rationale": "Confirm access review with an authorized person.",
                "missing_evidence": ["Reviewer confirmation"],
                "contradictory_evidence": ["Prior review was incomplete"],
                "uncertainty": "The assessment remains advisory.",
                "citations": [{"artifact_id": self.output_artifact, "ordinal": 0}],
            })
            return SimpleNamespace(
                output=output, provider_id="synthetic", model="fixture-v1",
                prompt_version="grc-cited-proposal-v2", synthetic=True,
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
        assert await db.scalar(select(GrcConclusion.id).where(
            GrcConclusion.assessment_id == UUID(assessment.json()["id"])
        )) is None

    own = await client.get(f"{path}/proposals/{proposal['id']}", headers=author)
    assert own.status_code == 200
    async with db_factory() as db:
        older = await db.get(GrcProposal, UUID(proposal["id"]))
        historical_id = uuid4()
        db.add(GrcProposal(
            id=historical_id, org_id=older.org_id, assessment_id=older.assessment_id,
            version_id=older.version_id, control_id=older.control_id,
            requested_by=older.requested_by, query=older.query, status="succeeded",
            finished_at=datetime.now(UTC), provider_id=older.provider_id,
            model=older.model, prompt_version="grc-cited-proposal-v1",
            result={key: value for key, value in older.result.items() if key not in {
                "missing_evidence", "contradictory_evidence", "uncertainty",
            }},
        ))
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
    assert (await client.post(
        proposal_path, headers=tenant_a.headers("viewer"), json={"query": "access review"}
    )).status_code == 403

    fake.output_artifact = uuid4()
    fabricated = await client.post(proposal_path, headers=author, json={"query": "access review"})
    assert fabricated.status_code == 422
    fake.output_artifact = artifact_id
    supersede = await client.post(
        f"{path}/evidence/{evidence.json()['id']}/revisions", headers=author,
        json={"source": "fixture", "description": "New evidence"},
    )
    assert supersede.status_code == 201, supersede.text
    stale = await client.get(f"{path}/proposals/{proposal['id']}", headers=author)
    assert stale.status_code == 200
    assert stale.json()["current"] is False
    no_current = await client.post(proposal_path, headers=author, json={"query": "access review"})
    assert no_current.status_code == 409
