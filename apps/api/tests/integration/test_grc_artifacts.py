"""Real PostgreSQL artifact workflow with injected object storage and antivirus."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import DBAPIError

from orchestrasecai.api.services.grc_artifacts import persist_chunk_embeddings, search_artifacts
from orchestrasecai.api.v1 import grc_artifacts
from orchestrasecai.config import get_settings
from orchestrasecai.domain.evidence.parser import RejectedDocument
from orchestrasecai.persistence.tables.grc import GrcAssessment, GrcEvidence, GrcEvidenceRevision
from orchestrasecai.persistence.tables.grc_artifact import (
    GrcArtifact,
    GrcArtifactChunk,
    GrcArtifactUploadIntent,
)
from orchestrasecai.workers.tasks import grc_artifacts as worker

pytestmark = pytest.mark.asyncio
BASE = "/api/v1/grc"
DOCUMENT = b"quarterly access review enabled with synthetic personnel data"


async def process_fixture(db_factory, artifact_id):
    # Other tests index synthetic quarantined rows without backing objects.
    # Exercise the real SKIP LOCKED claim without consuming their work.
    async with db_factory.begin() as guard:
        await guard.execute(
            select(GrcArtifact.id)
            .where(GrcArtifact.status == "quarantined", GrcArtifact.id != UUID(artifact_id))
            .with_for_update(skip_locked=True)
        )
        assert await worker.process_grc_artifact_task({})


class MemoryStore:
    def __init__(self):
        self.objects = {}

    def put(self, key, stream, size):
        self.objects[key] = stream.read()
        assert len(self.objects[key]) == size

    def read(self, key, size):
        assert len(self.objects[key]) == size
        return self.objects[key]

    def delete(self, key):
        self.objects.pop(key, None)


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
    await process_fixture(db_factory, artifact["id"])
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
    assert search.json()[0]["language"] == "unknown"
    assert search.json()[0]["language_confidence"] == 0.0
    assert search.json()[0]["table_cells"] is None
    vector = [1.0] + [0.0] * 383  # deterministic synthetic vector; no provider or external data
    from orchestrasecai.ai.grc_gateway import embeddings, policy
    from orchestrasecai.ai.grc_gateway import tenant as tenant_policy
    from orchestrasecai.ai.grc_gateway.policy import (
        DeploymentPolicy,
        ProviderConfig,
        ProviderKind,
        ProviderRoute,
        TenantPolicy,
    )

    selected = TenantPolicy(routes={"artifact_embedding": ProviderRoute(primary="local")})
    deployment = DeploymentPolicy(provider_configs=(ProviderConfig(
        id="local", kind=ProviderKind.OPENAI_COMPATIBLE, model="embed-v1",
        private=True, base_url="http://127.0.0.1:59002/v1",
    ),))
    async def tenant_settings(_org_id):
        return selected

    async def synthetic_embed(**_kwargs):
        return "local@embed-v1", vector

    class Queue:
        def __init__(self):
            self.jobs = []

        async def enqueue_job(self, name, artifact_id):
            self.jobs.append((name, artifact_id))

    queue = Queue()
    monkeypatch.setattr(tenant_policy, "load_tenant_policy", tenant_settings)
    monkeypatch.setattr(policy, "load_deployment_policy", lambda: deployment)
    monkeypatch.setattr(embeddings, "embed_private_text", synthetic_embed)
    assert await worker.embed_grc_artifact_task({"redis": queue}, artifact["id"])
    assert queue.jobs == [("embed_grc_artifact_task", artifact["id"])]
    async with db_factory() as db:
        assessment = await db.get(GrcAssessment, UUID(run.json()["id"]))
        generated = await search_artifacts(
            db, assessment, "unmatched", query_embedding=vector, model_id="local@embed-v1"
        )
        assert [hit["artifact_id"] for hit in generated] == [UUID(artifact["id"])]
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
    await process_fixture(db_factory, rejected["id"])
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


async def test_orphan_reconciliation_and_retention_keep_provenance(
    api, db_factory, tenant_a, monkeypatch
):
    client, _ = api
    author = tenant_a.headers("analyst")
    store = MemoryStore()
    monkeypatch.setattr(worker, "artifact_store", lambda: store)
    monkeypatch.setattr(worker, "async_session_factory", db_factory)
    framework = (await client.get(f"{BASE}/frameworks", headers=author)).json()["items"][0]
    versions = await client.get(f"{BASE}/frameworks/{framework['id']}/versions", headers=author)
    version = versions.json()["items"][0]["id"]
    run = await client.post(
        f"{BASE}/assessments",
        headers=author,
        json={"title": "Retention fixture", "version_id": version},
    )
    assert run.status_code == 201, run.text
    assessment_id = UUID(run.json()["id"])
    now = datetime.now(UTC)
    orphan_id = uuid4()
    artifact_id = uuid4()
    active_id = uuid4()
    data = b"synthetic expired evidence text"

    async with db_factory() as db:
        intent = GrcArtifactUploadIntent(
            id=orphan_id,
            org_id=tenant_a.org_id,
            assessment_id=assessment_id,
            created_at=now - timedelta(minutes=15),
        )
        db.add(intent)
        evidence = GrcEvidence(
            org_id=tenant_a.org_id,
            assessment_id=assessment_id,
            title="Expired synthetic evidence",
            created_by=tenant_a.users["analyst"],
        )
        db.add(evidence)
        await db.flush()
        revision = GrcEvidenceRevision(
            org_id=tenant_a.org_id,
            assessment_id=assessment_id,
            evidence_id=evidence.id,
            revision=1,
            source="fixture://retention",
            description="Expired synthetic content",
            created_by=tenant_a.users["analyst"],
            registered_at=now - timedelta(days=400),
            expires_at=now - timedelta(days=310),
        )
        db.add(revision)
        await db.flush()
        artifact = GrcArtifact(
            id=artifact_id,
            org_id=tenant_a.org_id,
            assessment_id=assessment_id,
            evidence_id=evidence.id,
            evidence_revision_id=revision.id,
            filename="expired.txt",
            media_type="text/plain",
            size_bytes=len(data),
            sha256=sha256(data).hexdigest(),
            classification="internal",
            status="ready",
            attempts=1,
            purge_after=now - timedelta(days=1),
        )
        db.add(artifact)
        await db.flush()
        db.add(GrcArtifactChunk(
            org_id=tenant_a.org_id,
            assessment_id=assessment_id,
            artifact_id=artifact_id,
            ordinal=0,
            page=1,
            section="Fixture",
            content=data.decode(),
        ))
        active_evidence = GrcEvidence(
            org_id=tenant_a.org_id,
            assessment_id=assessment_id,
            title="Current synthetic evidence",
            created_by=tenant_a.users["analyst"],
        )
        db.add(active_evidence)
        await db.flush()
        active_revision = GrcEvidenceRevision(
            org_id=tenant_a.org_id,
            assessment_id=assessment_id,
            evidence_id=active_evidence.id,
            revision=1,
            source="fixture://current",
            description="Current synthetic content",
            created_by=tenant_a.users["analyst"],
            registered_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=89),
        )
        db.add(active_revision)
        await db.flush()
        active = GrcArtifact(
            id=active_id,
            org_id=tenant_a.org_id,
            assessment_id=assessment_id,
            evidence_id=active_evidence.id,
            evidence_revision_id=active_revision.id,
            filename="current.txt",
            media_type="text/plain",
            size_bytes=len(data),
            sha256=sha256(data).hexdigest(),
            classification="internal",
            status="ready",
            attempts=1,
            purge_after=now - timedelta(days=1),
        )
        db.add(active)
        await db.commit()
        orphan_key = intent.storage_key
        artifact_key = artifact.storage_key
        active_key = active.storage_key

    store.objects[orphan_key] = b"orphaned bytes"
    store.objects[artifact_key] = data
    store.objects[active_key] = data
    async with db_factory() as db:
        with pytest.raises(DBAPIError):
            await db.execute(delete(GrcArtifactChunk).where(
                GrcArtifactChunk.artifact_id == artifact_id
            ))
        await db.rollback()
    assert await worker.reconcile_grc_upload_intent_task({})
    assert orphan_key not in store.objects
    assert await worker.purge_grc_artifact_task({})
    assert artifact_key not in store.objects
    assert active_key in store.objects
    assert not await worker.purge_grc_artifact_task({})
    async with db_factory() as db:
        assert await db.get(GrcArtifactUploadIntent, orphan_id) is None
        retained = await db.get(GrcArtifact, artifact_id)
        assert retained.sha256 == sha256(data).hexdigest()
        assert retained.status == "purged" and retained.purged_at is not None
        assert (await db.get(GrcArtifact, active_id)).status == "ready"
        assert not list(await db.scalars(
            select(GrcArtifactChunk).where(GrcArtifactChunk.artifact_id == artifact_id)
        ))
    path = f"{BASE}/assessments/{assessment_id}/artifacts/{artifact_id}"
    assert (await client.get(f"{path}/download", headers=author)).status_code == 409
