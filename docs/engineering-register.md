# Engineering register

## Backlog

| Priority | Work | State and dependency |
| --- | --- | --- |
| Released Alpha | PRs #9, #3, #8, #11, #10 and #12 | Merged on main at e278a118. Hosted CI passed. The v0.2.0-alpha tag points to this commit. |
| Beta P0 | Evidence artifacts, bounded text extraction and retention | Drafts [#14](https://github.com/laithtak/OrchestraSecAI/pull/14), [#17](https://github.com/laithtak/OrchestraSecAI/pull/17) and [#27](https://github.com/laithtak/OrchestraSecAI/pull/27) passed hosted CI and combine in [#28](https://github.com/laithtak/OrchestraSecAI/pull/28). Live private storage/scanner qualification remains [#25](https://github.com/laithtak/OrchestraSecAI/issues/25). |
| Beta P0 | Regulatory draft and publication workflow | Draft [#18](https://github.com/laithtak/OrchestraSecAI/pull/18) passed hosted CI for synthetic catalogs. Real GCC content requires verified rights and review [#26](https://github.com/laithtak/OrchestraSecAI/issues/26). |
| Beta P0 | Model gateway, AI settings, retrieval and cited proposals | Drafts [#15](https://github.com/laithtak/OrchestraSecAI/pull/15), [#20](https://github.com/laithtak/OrchestraSecAI/pull/20), [#21](https://github.com/laithtak/OrchestraSecAI/pull/21), [#22](https://github.com/laithtak/OrchestraSecAI/pull/22), [#23](https://github.com/laithtak/OrchestraSecAI/pull/23) and [#29](https://github.com/laithtak/OrchestraSecAI/pull/29) passed hosted CI. Durable agent workflow remains [#31](https://github.com/laithtak/OrchestraSecAI/issues/31). |
| Beta P0 | Document intelligence and evaluation | Drafts [#19](https://github.com/laithtak/OrchestraSecAI/pull/19) and [#36](https://github.com/laithtak/OrchestraSecAI/pull/36) passed hosted evaluation and language-hint CI. Bounded OCR [#37](https://github.com/laithtak/OrchestraSecAI/pull/37) and reliable CSV row structure [#38](https://github.com/laithtak/OrchestraSecAI/pull/38) are pending hosted CI. Configured embeddings and DOCX table structure remain [#30](https://github.com/laithtak/OrchestraSecAI/issues/30). |
| Beta P1 | Vulnerability intelligence workspace and triage | Drafts [#16](https://github.com/laithtak/OrchestraSecAI/pull/16), [#33](https://github.com/laithtak/OrchestraSecAI/pull/33) and [#34](https://github.com/laithtak/OrchestraSecAI/pull/34) passed hosted CI and combine in [#35](https://github.com/laithtak/OrchestraSecAI/pull/35). Live import browser qualification remains. |
| Later | SOC, anomaly detection, authorized assessment and response | Require explicit operational approval. |

## Beta dependencies

| Priority | Work | Entry condition |
| --- | --- | --- |
| P0 | Alpha integration and v0.2.0-alpha release | Latest-head review and CI for #9, #3, #8, #11, #10 and #12. Preserve both dependency chains. Publish reconciliation before combining migration branches, then verify migration and combined browser/API acceptance. |
| P0 | Evidence upload, quarantine, extraction and private object storage | Existing assessment/evidence authorization and revision identity. Validate storage, scanner and parser failure states independently of model work. |
| P0 | Source-bound retrieval and cited proposal | Ready artifact metadata and chunk contract. Add tenant filters and citation validation before invoking a model. |
| P0 | Organization model policy and provider adapters | Coordinate provider and proposal request contracts. Validate private-only and budget policy before adding live provider use. |
| P0 | Live bilingual document and AI workspace | Stable upload, preview, retrieval and proposal contracts. Keep human review and readiness in the existing workspace. |
| P0 | Vulnerability workspace and candidate gap associations | Integrate import and advisories after migration reconciliation. Scope links to the same organization and exact control version. |
| P1 | Regulatory ingestion and publication | Publisher metadata, a controlled publication workflow and immutable versions. Real NCA ECC-2:2024 material requires verified rights and qualified review. |
| P1 | Hybrid ranking, OCR, evaluation and production qualification | Replayable synthetic cases, source-aware indexing, and permitted local/commercial provider environments. Record which modality and model checks ran. |

## Architecture decisions

| ID | Decision | Reason |
| --- | --- | --- |
| GRC-001 | Resolve the complete inventory by exact framework ID and version and use the deterministic readiness function. | The full inventory accounts for omitted controls. Stable edition identity preserves the interpretation of older assessments. |
| GRC-002 | Keep the GRC API and domain in the existing FastAPI modular monolith and use PostgreSQL for persistence. | Hosted and private deployments share the workflow within the existing infrastructure budget. |
| GRC-003 | Seed a synthetic framework for demonstration. | The pilot requires regulatory provenance, approved content rights and expert interpretation. |
| GRC-004 | Store evidence revisions, conclusion submissions, mappings and reviews as immutable history. | Review refers to the exact conclusion and evidence originally considered. Supersession and expiry affect current readiness while retaining the inputs to prior decisions. |
| GRC-005 | Apply organization and version keys to dependent data and serialize evidence and review mutations at the assessment. | This constrains cross-tenant references and prevents incompatible concurrent state transitions. |
| GRC-006 | Grant review and approval explicitly to the organization owner role for the Alpha. Deny self-review. | Business authority is separate from infrastructure administration. Production role assignment remains provisional. |
| GRC-007 | Register bounded evidence metadata in PostgreSQL. Apply provisional expiry at 90 days from server registration. | This supports review and revision history using the current stack. File storage, retention and per-framework expiry require pilot decisions. |

| Beta decision | Status | Rationale |
| --- | --- | --- |
| GRC-008. Model evidence artifacts as immutable revision-bound objects with separately tracked processing state. | Approved design direction. | Tenant authorization, content scanning and digest verification apply before preview, distribution or retrieval. |
| GRC-009. Start with PostgreSQL text retrieval and source-bound citations. | Initial engineering default. | It supports early end-to-end verification without an additional vector service. Beta acceptance also requires pgvector integration and hybrid ranking. |
| GRC-010. Centralize inference policy at the model gateway. | Approved design direction. | Apply tenant provider policy, credentials, data classification, timeout and budget before dispatch. Enforce the same policy on fallback. |
| GRC-011. Keep model proposals and authoritative control reviews separate. | Approved design direction. | Structured model outputs carry citations and provenance. Independently authorized review and deterministic freshness drive approved results. |
| GRC-012. Require reviewed publication and retain exact edition sources. | Approved design direction. | Synthetic framework content stays clearly identified while real publisher rights, applicability and expert review remain unresolved. |
| GRC-013. Persist upload intent before object PUT and lease orphan reconciliation and retention purge. | Implemented in draft #27. | Recovery can identify an object whose artifact row did not commit, while purge removes bytes and chunks only after eligibility checks. |
| GRC-014. Sequence the triage schema after the Beta artifact/catalog merge point. | Implemented in draft #35. | One 010 Alembic head upgrades fresh and staged schemas without losing independent feature histories. |
| GRC-015. Treat vulnerability candidate gaps as advisory associations. | Implemented in drafts #33–#35. | Finding links cannot mutate approved conclusions or deterministic readiness. |

The [PRD](product/prd.md) records requirements and unresolved product decisions. The [traceability matrix](product/requirements-traceability.md) records acceptance evidence. See also the [GRC system design](architecture/grc-system-design.md), [data model](architecture/grc-data-model.md) and [threat model](architecture/grc-threat-model.md).

## Implementation log

- 2026-11-30, Amman. Added the deterministic readiness foundation and versioned in-memory registry with synthetic fixtures. [PR #3](https://github.com/laithtak/OrchestraSecAI/pull/3) · [PR #8](https://github.com/laithtak/OrchestraSecAI/pull/8)
- 2026-11-30, Amman. Proposed least-privilege CI for stacked pull requests. [PR #9](https://github.com/laithtak/OrchestraSecAI/pull/9)
- 2026-11-30, Amman. Consolidated the Alpha requirements and recorded unresolved decisions from the provisional GCC pilot roadmap. Documented the design for tenant-scoped persistence, business approval and evidence freshness. [GCC pilot roadmap](https://github.com/laithtak/OrchestraSecAI/blob/chore/aegentra-claude-autonomy/docs/product/roadmap.md)

- 2026-11-30, Amman. Delivered the PostgreSQL catalog and assessment workflow, REST API, web workspace, and local synthetic actors. [PR #11](https://github.com/laithtak/OrchestraSecAI/pull/11)
- 2026-11-30, Amman. Added independently reviewable vulnerability intelligence changes for tenant-owned CSV/JSON imports and fixed-source advisory provenance and freshness. [PR #10](https://github.com/laithtak/OrchestraSecAI/pull/10) · [PR #12](https://github.com/laithtak/OrchestraSecAI/pull/12)

- 2026-11-30, Amman. Reconciled the Beta assignment with the PRD, traceability matrix and architecture records. Recorded the conditional Alpha integration sequence and Beta evidence, retrieval, gateway and verification dependencies. Confirmed initial engineering defaults separately from approved product requirements.
- 2026-12-01, Amman. Tagged the verified Alpha main commit, published independent Beta drafts #14–#23 and #27, then reconciled them in draft #28 with a DDL-free 009 Alembic merge point.
- 2026-12-01, Amman. Added proposal inspection #29 and vulnerability triage API/UI #33–#34, then reconciled their routes and migration as 010 in draft #35. Began conservative language hints in draft #36.

## Testing evidence

Verification for PR #8 was local on Python 3.12 with PostgreSQL 16, Redis 7 and mock AI. `ruff check src tests`, `alembic upgrade head`, `npm run lint` and `npm run build` passed. `pytest -q -rs` passed 250 API tests with zero skips, including 13 registry cases. [PR #8](https://github.com/laithtak/OrchestraSecAI/pull/8)

On the Alpha branch, local Alembic upgrades applied through `004_grc_alpha` on PostgreSQL 16. Ruff and all 263 API tests passed, including ten GRC API workflow/security cases and two database integrity cases, with Redis 7 and mock AI. Web lint, TypeScript and the production build passed. The first full API run inherited `SEED_ENABLED=false` from the browser-server configuration, which caused the production-defaults test to fail. The successful rerun used the API suite's usual environment.

Hosted API and web results are tracked against the tested commits. [PR #3](https://github.com/laithtak/OrchestraSecAI/actions/runs/46497996963) · [PR #8](https://github.com/laithtak/OrchestraSecAI/actions/runs/46498281308) · [PR #11 initial build](https://github.com/laithtak/OrchestraSecAI/actions/runs/46498808231) · [PR #10](https://github.com/laithtak/OrchestraSecAI/actions/runs/46498397944)

Alpha API verification ran locally on PostgreSQL 16 and Redis 7. A fresh `alembic upgrade head` applied revisions 001 through `004_grc_alpha`. `pytest -q -rs tests/integration/test_api_grc.py` passed 10 tests with zero skips. The tests cover authentication, the full inventory, approval and rejection, retained conclusion and evidence history, supersession, expiry, concurrent reviews, role and tenant isolation, invalid inputs, OpenAPI and remediation. Running `python scripts/seed_grc_demo.py` twice produced three actors across the two demo organizations.

Local Chromium 156 passed the persisted workflow with independent author and reviewer
accounts and a second tenant. Approval raised readiness and coverage to 33.3% on
the three-control demo. Superseding the evidence returned both to 0%, exposed an
insufficient-evidence gap and preserved revision history. The other tenant received
404 for assessment and evidence reads. The test also exercised the Arabic right-to-left
layout. The loopback test server used a test-only rate limit.

An isolated integration rehearsal reconciled the two router/model export conflicts
and applied a DDL-free migration merge point. Fresh, GRC-first and vulnerability
import-first databases reached the same schema. All 285 API tests passed on the
rehearsal branch. The published workstreams remain separate for review.


## Integrated state on 2026-12-01

Main e278a118ea45299669f5b5164407534f23978052 contains all six authorized Alpha PRs. Hosted CI passed on that commit at https://github.com/laithtak/OrchestraSecAI/actions/runs/46504720548. Independent rehearsals covered fresh, GRC-first, vulnerability-first and combined migration paths with one head and equivalent schemas. Main includes the import connection-release fix and advisory per-CVE projection fix. The v0.2.0-alpha tag was created at that commit. No production deployment was performed.

## Beta implementation and testing on 2026-12-01

- Draft [PR #14](https://github.com/laithtak/OrchestraSecAI/pull/14) adds private evidence artifacts, fail-closed malware scanning, bounded extraction and current-revision retrieval. Hosted [API/web run 46600372785](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600372785) passed on `a1b4628`, including migration upgrade and PostgreSQL tests. No live object store or scanner test ran.
- Draft [PR #15](https://github.com/laithtak/OrchestraSecAI/pull/15) adds the model-agnostic policy gateway. Hosted [run 46600023395](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600023395) passed on `86fca07`; 25 focused gateway unit tests passed locally. No external provider was called.
- Draft [PR #16](https://github.com/laithtak/OrchestraSecAI/pull/16) adds the vulnerability import and advisory UI. Hosted [run 46600385563](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600385563) passed on `dee6893`. A live browser import was not exercised.
- Drafts [#17](https://github.com/laithtak/OrchestraSecAI/pull/17), [#18](https://github.com/laithtak/OrchestraSecAI/pull/18), [#19](https://github.com/laithtak/OrchestraSecAI/pull/19) and [#20](https://github.com/laithtak/OrchestraSecAI/pull/20) contain artifact UI, synthetic catalog governance, bilingual retrieval evaluation and AI settings UI respectively. Their hosted CI was pending when this checkpoint was written. Local lint/typecheck passed for #17 and #20; local Ruff and four metric unit tests passed for #19. Database-backed catalog and retrieval evaluation tests are deferred to hosted CI because the restored environment has no Docker socket.

On their current review heads, drafts #17 through #23 and #27 passed hosted API and web CI. Adversarial tests in #21 exposed unsafe external inference URLs and ambiguous provider envelopes; the fixes are included in #23's proposal branch. PR #22 uses pgvector within PostgreSQL and its embedding foreign key cascades on retained chunk deletion. PR #27 adds upload intents and leased retention purge. Draft integration #28 reconciles the catalog and three artifact-descended Alembic heads with DDL-free revision 009.

The first combined run found three synthetic fixtures missing the required retention deadline; commit `b189d02` corrected them. [Hosted run 46606235604](https://github.com/laithtak/OrchestraSecAI/actions/runs/46606235604) then passed 361 API tests, one GRC browser test, web checks and four fresh/staged PostgreSQL migration paths converging to one equivalent 009 schema. Expanded draft [#35](https://github.com/laithtak/OrchestraSecAI/pull/35) then combined proposal UI and triage API/UI. [Hosted run 46607173604](https://github.com/laithtak/OrchestraSecAI/actions/runs/46607173604) passed 364 API tests, one GRC browser test, web checks and four migration paths converging to equivalent 010 schemas. [Hosted run 46607723791](https://github.com/laithtak/OrchestraSecAI/actions/runs/46607723791) passed 366 API tests, one browser test, web checks and four paths converging to 011 for language PR #36. OCR #37 passed six focused local unit tests and one real image-only PDF parser smoke run; CSV structure #38 passed eight focused local tests. Their hosted CI is pending. No live private storage, scanner, model provider, licensed regulatory corpus, Arabic OCR pack or vulnerability import browser test is claimed.

## 2026-12-05 integrated baseline correction

Main `afcbfede3ed725035f5c84783545de8faa3c7e87` contains the reviewed Beta implementation. [Hosted CI 46865424084](https://github.com/laithtak/OrchestraSecAI/actions/runs/46865424084) passed API and web jobs. The earlier review-branch status above is historical. The [current requirements matrix](product/requirements-traceability.md#current-implementation-matrix-2026-12-05) distinguishes implemented code from deployment and product qualification. Issue #24 was closed after the integration gate; #25, #26, #30, #31 and #32 remain open. GitHub branch-protection read returned HTTP 403 to the current integration, so enforcement is unverified and should be reviewed by a repository administrator.
