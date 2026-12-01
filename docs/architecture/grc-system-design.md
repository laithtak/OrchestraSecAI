# GRC Alpha system design

This document records the design for the GRC Alpha under [issue #5](https://github.com/laithtak/OrchestraSecAI/issues/5). The implementation and verification status appear in the [engineering register](../engineering-register.md). [Platform architecture](../architecture.md)

```mermaid
flowchart LR
    Analyst["Organization analyst"] --> UI["Next.js GRC workspace"]
    Reviewer["Organization reviewer"] --> UI
    Client["REST client"] --> Auth["FastAPI authentication and GRC permissions"]
    UI --> Auth
    Auth --> Rules["GRC workflows and readiness"]
    Rules --> DB[("PostgreSQL")]
```

## Boundaries

| Layer | Alpha responsibility |
| --- | --- |
| Next.js | Framework and control browser, assessment workspace, evidence registration, review, result display, assessment history and remediation overview. Localized copy and logical layout properties provide a path to Arabic RTL. The server determines the displayed score and effective control status. |
| FastAPI | Versioned `/api/v1/grc` routes, strict Pydantic inputs, typed responses, bounded lists, and permission and tenant checks. The OpenAPI schema defines concrete resource paths and field names. |
| Domain | Resolve the pinned inventory, derive effective statuses from current conclusions and evidence, and apply the existing deterministic scoring functions. |
| PostgreSQL | Store global catalog and organization-owned runs, evidence, conclusions, reviews and remediation. Constrain references across tenant, assessment and version boundaries. |
| Redis, ARQ, LangGraph | Continue supporting the existing platform. The GRC request path uses PostgreSQL and deterministic API code. |

The existing JWT authentication dependency reads the active user, organization and role from PostgreSQL. GRC uses independent permission checks for framework discovery, assessment reads and writes, evidence management, review, approval, remediation and audit history. In the Alpha role mapping the organization owner has explicit review and approval grants. The administrator role has no review or approval grant. A submitter cannot review their own conclusion. Production business delegation remains a product decision.

## Workflow and scoring

1. Seed the synthetic `demo-grc` version 1 catalog. An assessment pins an immutable published version.
2. Register organization-owned evidence metadata on an assessment. Each revision records server-derived time and expiry. Registering a later revision supersedes the earlier one while preserving history.
3. Submit a conclusion with exact evidence revision references. Require a rationale for an applicability exclusion. A subsequent conclusion replaces the prior one in live readiness immediately and requires its own review. Pending and rejected conclusions contribute no readiness or coverage, while the previous approval remains in history.
4. Record human review against the exact current conclusion. Serialize review, conclusion and evidence mutations under a common assessment lock. Multi-query reads take a shared lock so each response sees consistent assessment state. Successful writes are acknowledged after the database transaction commits.
5. Read the pinned inventory and derive current effective statuses for readiness and gaps. Evidence is current when every mapped revision is the latest revision for its evidence record and the server clock precedes expiry. An evidence-backed conclusion requires mapped evidence to count as validated. The provisional Alpha lifetime is 90 days from server registration.
6. Calculate readiness from compliant controls plus half credit for partially compliant controls, divided by applicable controls. Calculate coverage from applicable controls with a validated compliant, partial or non-compliant conclusion. Missing and unapproved conclusions stay unassessed. An approved conclusion with stale evidence becomes insufficient evidence. An approved non-applicability decision removes a control from the denominator. An empty applicable inventory yields an undefined readiness and coverage percentage.

The Alpha presents readiness at query time. Retained catalog, evidence and review records preserve the inputs needed to reproduce historical decisions. An as-of reporting API requires a product decision about historical scoring policy and exports.

## Operational design

Use the existing PostgreSQL backup and deployment topology for SaaS and customer-managed installations. The Alpha introduces no additional services or recurring infrastructure spend. The assessment workspace registers bounded metadata such as a title, source and description. Treat source text as untrusted data without dereferencing it. File storage, regulatory content licensing, production evidence retention and governance actor provisioning remain pilot decisions.

Each implementation branch uses a disposable PostgreSQL and Redis environment for automated checks. Integrate the foundation PR and its versioned-registry follow-up in order after approval, then retarget the stacked Alpha PR to the integrated base. Coordinate revision lineage with the separate vulnerability import branch before integrating both.

## Run the synthetic demo locally

Use a disposable PostgreSQL database and Redis instance bound to loopback. The [README](../../README.md#tests) shows how to start them and set `DATABASE_URL`, `DATABASE_URL_SYNC`, `REDIS_URL` and `APP_ENV=test`.

From `apps/api` in the local API environment, apply the migrations, seed the demo actors with a test password at the prompt, and start the API.

```bash
alembic upgrade head
python scripts/seed_grc_demo.py
uvicorn orchestrasecai.main:app --host 127.0.0.1 --port 8000
```

From `apps/web`, start the frontend against that API.

```bash
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev
```

1. Sign in at `http://localhost:3000` as `grc-author@orchestra.example`. Open GRC at `/grc`, choose the synthetic demonstration framework version 1 and create a run.
2. Register test evidence with a title, a source such as `fixture://access-review`, and a description. Link the current revision to `DEMO-01` and submit a compliant conclusion.
3. Sign in as `grc-reviewer@orchestra.example` and approve that conclusion. The run shows three applicable controls, one validated control, and readiness and coverage of one third.
4. Sign in again as the author and create a new revision of the same evidence. The earlier approval remains in history, while the control status becomes insufficient evidence and both aggregate percentages fall to zero.
5. Sign in as `grc-outsider@orchestra.example`. The original run is absent from the assessment list, and a direct request for its API resource returns HTTP 404.

Use the seed script with a loopback database in development or test mode. It accepts the password via its prompt or the `OSC_GRC_DEMO_PASSWORD` environment variable. The same test password is assigned to newly created local demo accounts. Re-running the seed script preserves existing accounts and passwords. The catalog and results are synthetic and describe an internal readiness measure.

For the automated Chromium scenario, use a loopback API on port 58001 with CORS
origin `http://127.0.0.1:53100`, or set `GRC_E2E_API_URL` to the actual loopback
API origin. From `apps/web`, install Chromium with `npx playwright install chromium`
and run `npm run test:e2e` with `GRC_E2E_AUTHOR_EMAIL`, `GRC_E2E_REVIEWER_EMAIL`,
`GRC_E2E_OTHER_EMAIL`, and their matching `*_PASSWORD` environment variables.
The test starts its own Next.js server on port 53100. The pull request workflow
provisions a disposable PostgreSQL database, Redis, and test accounts to exercise
the same browser path.

## Beta document and inference boundaries

The Alpha assessment and readiness path remains authoritative. The following boundaries govern the Beta workstreams. The traceability matrix tracks implementation and verification at each boundary.

```mermaid
flowchart LR
    User["Tenant workspace"] --> API["FastAPI evidence and proposal API"]
    API --> DB[("PostgreSQL tenant state")]
    API --> Quarantine[("Private object quarantine")]
    Quarantine --> Worker["Scan and bounded extraction"]
    Worker --> Ready[("Private ready artifacts")]
    Worker --> Index[("PostgreSQL retrieval index")]
    DB --> Index
    Index --> Proposal["Bounded proposal workflow"]
    Proposal --> Gateway["Tenant inference policy"]
    Gateway --> Model["Permitted model provider"]
    Proposal --> DB
    Reviewer["Independent reviewer"] --> API
```

| Boundary | Design |
| --- | --- |
| Artifact intake | Upload at `/api/v1/grc/assessments/{assessment_id}/evidence/{evidence_id}/artifacts` creates a new evidence revision. The server derives ownership and SHA-256, binds object identity to the revision, and starts it in quarantine. The initial byte limit is 50 MiB. |
| Processing and distribution | States are quarantined, processing, ready, rejected and failed. Authorize downloads and extracted plain-text preview against the requesting user's organization and a ready artifact. A detected threat, scanner failure or inconsistent digest blocks promotion. |
| Catalog governance | Retain exact publisher, jurisdiction, edition, scope and document hash. A reviewed version can publish an inventory with explicit control and evidence requirements and source references. A later edition has its own immutable identity. |
| Retrieval | Index extracted text and preserve source-bound chunk identifiers. The initial implementation uses bounded PostgreSQL text retrieval. Pgvector, OCR and reliable table extraction remain separate work. Recheck tenant, exact evidence revision and control context when building citations and when consuming proposals. |
| Inference policy | Resolve provider, model, credential reference, classification and egress policy on the server per organization and use case. Apply finite time and budget bounds, track actual usage separately from estimates, and decide fallback under the same privacy policy as primary inference. |
| Proposal workflow | Agents receive only the scoped document and regulatory context needed for a proposal. Validate structured output and citation identities after inference. Proposals retain model and prompt versions, uncertainty, time and evidence gaps. An authorized reviewer can create an independent authoritative decision through the existing review path. |
| Finding associations | Read-only candidate links between a finding and a GRC control gap help human triage. Vulnerability context contributes technical evidence and provenance through normal assessment review. |

### Storage consistency and operations

PostgreSQL owns artifact business state and object identity. Object storage and the database have separate commit boundaries. Track incomplete operations explicitly. Keep quarantined objects out of user-facing endpoints, and use retry-safe processing and reconciliation for interrupted object writes or jobs. Reverify the object digest before extraction and when reconciling inconsistent state. The current storage path writes an object before committing its revision. An object left behind by an interrupted or rejected registration remains private and unavailable through the API. Rollout requires a reconciliation and recovery procedure that compares object keys and digests with restored database references. Preserve all referenced objects and review commit-ambiguous cases before removing an unreferenced object.

Retention determines eligible object and derived-index deletion. The current implementation retains revision and index history. Freshness determines whether evidence contributes to readiness. The initial 90-day freshness setting is configurable and independent of the selected framework. Deletion and backup retention policies need a production decision covering review provenance, legal retention and customer-managed restores. Record the published behavior and verification in the engineering register when the retention workflow lands.

### Synthetic retrieval evaluation

From `apps/api` with migrated PostgreSQL, run the scoring unit tests and the bilingual retrieval evaluation. The HTTP test seeds synthetic ready index records and labeled queries to isolate ranking, citation provenance and filtering from the processing worker.

```bash
pytest -q -s tests/evaluation tests/integration/test_grc_retrieval_evaluation.py
```

Each English and Arabic group reports recall at five, mean reciprocal rank and local request latency. A no-match case tests that the search returns an empty result. Identical evidence outside the tenant or assessment, and quarantined, expired and superseded records, must never appear in the responses. Each hit must match the artifact, revision, hash and source location in the fixture.

The scorer can also record model-specific mapping, citation support against reference labels, status agreement, abstention, output validity and reported cost. Retrieval-only records leave those metrics undefined. These small synthetic labels check known evidence relationships. Qualified regulatory interpretation, external provider benchmarks and broader multilingual performance require separate evaluation.

The first local run on PostgreSQL 16 passed all six evaluation checks, including four scorer tests and two language groups. Each language had three synthetic queries. Recall at five and mean reciprocal rank were 1.0 in both groups. Median local request latency was 53.3 ms for English and 28.4 ms for Arabic in that run. Those timings describe the isolated test and exclude storage processing and model inference.
