"""Real PostgreSQL artifact workflow with injected object storage and antivirus."""

from hashlib import sha256
from uuid import UUID

import pytest

from orchestrasecai.api.services.grc_artifacts import persist_chunk_embeddings, search_artifacts
from orchestrasecai.api.v1 import grc_artifacts
from orchestrasecai.config import get_settings
from orchestrasecai.domain.evidence.parser import RejectedDocument
from orchestrasecai.persistence.tables.grc import GrcAssessment
from orchestrasecai.workers.tasks import grc_artifacts as worker

pytestmark = pytest.mark.asyncio
BASE = "/api/v1/grc"
DOCUMENT = b"quarterly access review enabled with synthetic personnel data"


class MemoryStore:
    def __init__(self):
        self.objects = {}

    def put(self, key, stream, size):
        self.objects[key] = stream.read()
        assert len(self.objects[key]) == size

    def read(self, key, size):
        assert len(self.objects[key]) == size
        return self.objects[key]


async def test_upload_requires_scanning_and_preserves_tenant_and_revision_boundaries(
    api, db_factory, tenant_a, tenant_b, monkeypatch
):
    client, _ = api
    author = tenant_a.headers("analyst")
    reviewer = tenant_a.headers()
    outsider = tenant_b.headers()
    store = MemoryStore()
    monkeypatch.setattr(get_settings(), "grc_artifact_bucket", "test-private")
    monkeypatch.setattr(get_settings(), "grc_artifact_clamd_socket", "/synthetic/clamd.sock")
    monkeypatch.setattr(grc_artifacts, "artifact_store", lambda: store)
    monkeypatch.setattr(worker, "artifact_store", lambda: store)
    monkeypatch.setattr(worker, "malware_scan", lambda _data: None)
    monkeypatch.setattr(worker, "async_session_factory", db_factory)
    framework = (await client.get(f"{BASE}/frameworks", headers=author)).json()["items"][0]
    versions = await client.get(f"{BASE}/frameworks/{framework['id']}/versions", headers=author)
    version = versions.json()["items"][0]["id"]
    run = await client.post(
        f"{BASE}/assessments",
        headers=author,
        json={"title": "Artifact demo", "version_id": version},
    )
    assert run.status_code == 201, run.text
    path = f"{BASE}/assessments/{run.json()['id']}"
    evidence = await client.post(
        f"{path}/evidence",
        headers=author,
        json={"title": "Policy", "source": "fixture", "description": "Synthetic"},
    )
    assert evidence.status_code == 201
    evidence_id = evidence.json()["id"]
    upload_path = f"{path}/evidence/{evidence_id}/artifacts"
    monkeypatch.setattr(get_settings(), "grc_artifact_clamd_socket", "")
    unavailable = await client.post(
        upload_path, headers=author, params={"filename": "policy.txt"}, content=DOCUMENT
    )
    assert unavailable.status_code == 503
    assert store.objects == {}
    monkeypatch.setattr(get_settings(), "grc_artifact_clamd_socket", "/synthetic/clamd.sock")
    uploaded = await client.post(
        upload_path, headers=author, params={"filename": "policy.txt"}, content=DOCUMENT
    )
    assert uploaded.status_code == 201, uploaded.text
    artifact = uploaded.json()
    assert artifact["status"] == "quarantined"
    assert artifact["sha256"] == sha256(DOCUMENT).hexdigest()
    artifact_path = f"{path}/artifacts/{artifact['id']}"
    assert (await client.get(f"{artifact_path}/preview", headers=author)).status_code == 409
    assert (await client.get(f"{artifact_path}/download", headers=outsider)).status_code == 404
    controls = (await client.get(f"{path}/controls", headers=author)).json()["items"]
    conclusion_path = f"{path}/controls/{controls[0]['id']}/conclusions"
    conclusion = {
        "status": "compliant",
        "rationale": "Reviewed",
        "evidence_revision_ids": [artifact["evidence_revision_id"]],
    }
    assert (await client.post(conclusion_path, headers=author, json=conclusion)).status_code == 409
    assert await worker.process_grc_artifact_task({})
    preview = await client.get(f"{artifact_path}/preview", headers=author)
    assert preview.json() == {"text": DOCUMENT.decode(), "truncated": False}
    download = await client.get(f"{artifact_path}/download", headers=author)
    assert download.content == DOCUMENT
    assert download.headers["content-type"] == "application/octet-stream"
    assert download.headers["content-disposition"].startswith("attachment;")
    assert (await client.get(f"{artifact_path}/preview", headers=outsider)).status_code == 404
    search = await client.get(
        f"{path}/artifact-search", params={"q": "access review"}, headers=author
    )
    assert search.status_code == 200, search.text
    assert search.json()[0]["sha256"] == artifact["sha256"]
    vector = [1.0] + [0.0] * 383  # deterministic synthetic vector; no provider or external data
    async with db_factory() as db:
        assessment = await db.get(GrcAssessment, UUID(run.json()["id"]))
        await persist_chunk_embeddings(
            db, assessment, UUID(artifact["id"]), "synthetic-v1", [(0, vector)]
        )
        await db.commit()
    async with db_factory() as db:
        assessment = await db.get(GrcAssessment, UUID(run.json()["id"]))
        semantic = await search_artifacts(
            db, assessment, "unmatched", query_embedding=vector, model_id="synthetic-v1"
        )
        assert [hit["artifact_id"] for hit in semantic] == [UUID(artifact["id"])]
        assert (
            await search_artifacts(
                db, assessment, "unmatched", query_embedding=vector, model_id="another-model"
            )
            == []
        )
        foreign = GrcAssessment(id=assessment.id, org_id=tenant_b.org_id)
        assert (
            await search_artifacts(
                db, foreign, "unmatched", query_embedding=vector, model_id="synthetic-v1"
            )
            == []
        )
        with pytest.raises(ValueError, match="tenant-owned"):
            await persist_chunk_embeddings(
                db, foreign, UUID(artifact["id"]), "synthetic-v2", [(0, vector)]
            )
        with pytest.raises(ValueError, match="384 dimensions"):
            await search_artifacts(
                db, assessment, "unmatched", query_embedding=[1.0], model_id="synthetic-v1"
            )
    assert (
        await client.get(f"{path}/artifact-search?q=access", headers=outsider)
    ).status_code == 404
    saved = await client.post(conclusion_path, headers=author, json=conclusion)
    assert saved.status_code == 201, saved.text
    approval = await client.post(
        f"{path}/conclusions/{saved.json()['id']}/review",
        headers=reviewer,
        json={"decision": "approve", "rationale": "Independent synthetic review"},
    )
    assert approval.status_code == 201
    assert (await client.get(f"{path}/readiness", headers=author)).json()["validated"] == 1

    async def new_artifact(name, data):
        result = await client.post(
            upload_path, headers=author, params={"filename": name}, content=data
        )
        assert result.status_code == 201, result.text
        return result.json()

    def scanner_reject(_data):
        raise RejectedDocument("Synthetic fixture rejected")

    monkeypatch.setattr(worker, "malware_scan", scanner_reject)
    rejected = await new_artifact("revised.txt", b"synthetic rejected file")
    assert await worker.process_grc_artifact_task({})
    assert (
        await client.get(f"{path}/artifacts/{rejected['id']}/download", headers=author)
    ).status_code == 409
    assert (await client.get(f"{path}/readiness", headers=author)).json()["validated"] == 0
    assert (await client.get(f"{path}/artifact-search?q=access", headers=author)).json() == []
    async with db_factory() as db:
        assessment = await db.get(GrcAssessment, UUID(run.json()["id"]))
        assert (
            await search_artifacts(
                db, assessment, "unmatched", query_embedding=vector, model_id="synthetic-v1"
            )
            == []
        )
    invalid = await client.post(
        upload_path, headers=author, params={"filename": "not-a.pdf"}, content=b"bad"
    )
    assert invalid.status_code == 415
    monkeypatch.setattr(get_settings(), "grc_artifact_max_bytes", 1024)
    oversized = await client.post(
        upload_path, headers=author, params={"filename": "big.txt"}, content=b"a" * 1025
    )
    assert oversized.status_code == 413
