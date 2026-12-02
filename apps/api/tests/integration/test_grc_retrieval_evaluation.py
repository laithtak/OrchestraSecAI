"""Apply labeled bilingual fixtures to the PostgreSQL retrieval endpoint."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from time import perf_counter
from uuid import uuid4

import pytest
from evaluation.grc_metrics import Prediction, Reference, score
from sqlalchemy import select

from orchestrasecai.persistence.tables.grc import (
    GrcAssessment,
    GrcEvidence,
    GrcEvidenceRevision,
    GrcFramework,
    GrcFrameworkVersion,
)

pytestmark = pytest.mark.asyncio
CORPORA = {
    "en": [
        ("access", "quarterly access review", "Quarterly access review of all active accounts."),
        ("recovery", "backup recovery", "Backup recovery test completed with a verified restore."),
        ("missing", "encryption key rotation", ""),
    ],
    "ar": [
        ("access", "مراجعة الوصول", "تم توثيق مراجعة الوصول للحسابات النشطة."),
        ("recovery", "استعادة النسخة الاحتياطية", "نجحت استعادة النسخة الاحتياطية في الاختبار."),
        ("missing", "تدوير مفاتيح التشفير", ""),
    ],
}
RANK_LIMIT = 5


async def _indexed_artifact(db, *, run, text, status="ready", expired=False, superseded=False):
    # Seed extraction outputs so this evaluation isolates ranking and citation lineage.
    from orchestrasecai.persistence.tables.grc_artifact import GrcArtifact, GrcArtifactChunk

    revision_at = datetime.now(UTC) - timedelta(days=91)
    if not expired:
        revision_at = datetime.now(UTC) - timedelta(days=1)
    scope = {"org_id": run.org_id, "assessment_id": run.id}
    evidence = GrcEvidence(**scope, title="Synthetic document", created_by=run.created_by)
    db.add(evidence)
    await db.flush()
    revision = GrcEvidenceRevision(
        **scope,
        evidence_id=evidence.id,
        revision=1,
        source="fixture://synthetic-retrieval-v1",
        description="Synthetic retrieval evaluation",
        created_by=run.created_by,
        registered_at=revision_at,
        expires_at=revision_at + timedelta(days=90),
    )
    db.add(revision)
    await db.flush()
    digest = sha256(text.encode("utf-8")).hexdigest()
    artifact = GrcArtifact(
        **scope,
        id=uuid4(),
        evidence_id=evidence.id,
        evidence_revision_id=revision.id,
        filename="fixture.txt",
        media_type="text/plain",
        size_bytes=len(text.encode("utf-8")),
        sha256=digest,
        classification="internal",
        status=status,
        attempts=1,
        purge_after=revision.expires_at + timedelta(days=365),
    )
    db.add(artifact)
    await db.flush()
    db.add(
        GrcArtifactChunk(
            **scope,
            artifact_id=artifact.id,
            ordinal=0,
            page=1,
            section="Synthetic record",
            content=text,
        )
    )
    if superseded:
        db.add(
            GrcEvidenceRevision(
                **scope,
                evidence_id=evidence.id,
                revision=2,
                source="fixture://synthetic-retrieval-v2",
                description="Replacement metadata",
                created_by=run.created_by,
                expires_at=datetime.now(UTC) + timedelta(days=90),
            )
        )
    return {
        "artifact_id": str(artifact.id),
        "evidence_revision_id": str(revision.id),
        "sha256": digest,
        "ordinal": 0,
        "page": 1,
        "section": "Synthetic record",
        "text": text,
    }


@pytest.mark.parametrize("language", ["en", "ar"])
async def test_postgresql_retrieval_against_synthetic_references(
    api, db_factory, tenant_a, tenant_b, language
):
    client, _ = api
    corpus = CORPORA[language]
    async with db_factory() as db:
        demo_version = await db.scalar(
            select(GrcFrameworkVersion.id)
            .join(GrcFramework, GrcFramework.id == GrcFrameworkVersion.framework_id)
            .where(GrcFramework.key == "demo-grc", GrcFrameworkVersion.version == "1")
        )
        run_a, run_b, other_run_a = [
            GrcAssessment(
                title="Synthetic retrieval evaluation",
                org_id=tenant.org_id,
                version_id=demo_version,
                created_by=tenant.users["analyst"],
            )
            for tenant in (tenant_a, tenant_b, tenant_a)
        ]
        db.add_all([run_a, run_b, other_run_a])
        await db.flush()
        known_document = {
            key: await _indexed_artifact(db, run=run_a, text=text)
            for key, _, text in corpus
            if text
        }
        matching_text = corpus[0][2]
        await _indexed_artifact(db, run=run_b, text=matching_text)
        await _indexed_artifact(db, run=other_run_a, text=matching_text)
        await _indexed_artifact(db, run=run_a, text=matching_text, status="quarantined")
        await _indexed_artifact(db, run=run_a, text=matching_text, expired=True)
        await _indexed_artifact(db, run=run_a, text=matching_text, superseded=True)
        await db.commit()

    references = []
    predictions = []
    index = {row["artifact_id"]: (key, row) for key, row in known_document.items()}
    endpoint = f"/api/v1/grc/assessments/{run_a.id}/artifact-search"
    for key, query, text in corpus:
        related = frozenset({key}) if text else frozenset()
        expected_status = "compliant" if text else "insufficient_evidence"
        references.append(
            Reference(key, language, related, related, expected_status, abstain=not text)
        )
        start = perf_counter()
        response = await client.get(
            endpoint,
            headers=tenant_a.headers("viewer"),
            params={"q": query, "limit": RANK_LIMIT},
        )
        latency_ms = 1000 * (perf_counter() - start)
        assert response.status_code == 200, response.text
        ranked = []
        for hit in response.json():
            assert hit["artifact_id"] in index, "Retrieved inaccessible or noncurrent evidence"
            source, expected = index[hit["artifact_id"]]
            assert {field: hit[field] for field in expected} == expected
            ranked.append(source)
        if not text:
            assert not ranked, "Unsupported query should return zero matching chunks"
        predictions.append(Prediction(key, tuple(ranked), latency_ms))

    scorecard = score(references, predictions, rank_limit=RANK_LIMIT)
    print(json.dumps({"engine": "postgresql-text", "language": language, **scorecard}))
    assert scorecard["retrieval_recall"] == 1.0
    assert scorecard["retrieval_mrr"] == 1.0
    assert scorecard["proposal_cases"] == 0

    denied = await client.get(
        endpoint,
        headers=tenant_b.headers(),
        params={"q": corpus[0][1], "limit": RANK_LIMIT},
    )
    assert denied.status_code == 404
