# Engineering register

## Backlog

| Priority | Work | State and dependency |
| --- | --- | --- |
| P0 | [Stacked pull request CI](https://github.com/laithtak/OrchestraSecAI/pull/9) | Hosted API and web checks passed. The equivalent workflow is on PR #3 and inherited by PR #8 and PR #11. |
| P0 | [GRC foundation](https://github.com/laithtak/OrchestraSecAI/pull/3) | Draft. Verified current main ancestry and hosted API/web checks. Awaiting integration approval. |
| P0 | [Versioned framework inventories](https://github.com/laithtak/OrchestraSecAI/pull/8) | Draft. Hosted API/web checks passed on the stack. Retarget after PR #3 integrates. [Issue #4](https://github.com/laithtak/OrchestraSecAI/issues/4) |
| P0 | [Tenant-scoped assessments and evidence review](https://github.com/laithtak/OrchestraSecAI/issues/5) | [PR #11](https://github.com/laithtak/OrchestraSecAI/pull/11) implements the database-backed workflow on PR #8. |
| P0 | GRC API, UI and end-to-end verification | [PR #11](https://github.com/laithtak/OrchestraSecAI/pull/11) contains the REST API and web workspace. |
| P0 | [Tenant-owned vulnerability report import](https://github.com/laithtak/OrchestraSecAI/issues/7) | [PR #10](https://github.com/laithtak/OrchestraSecAI/pull/10) passed local and hosted checks independently. Coordinate migration lineage before integrating both branches. |
| P1 | [Vulnerability advisory provenance and freshness](https://github.com/laithtak/OrchestraSecAI/issues/6) | [PR #12](https://github.com/laithtak/OrchestraSecAI/pull/12) stacks on the import PR and includes opt-in refresh from fixed public publishers. |
| Pilot | GCC framework content | Select a publisher and edition, verify usage rights, and confirm who approves interpretation. |
| Later | SOC event intake, assessment authorization records and incident response cases | Require separate product scope, tenant checks, retention policy and operational approvals. |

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

The [PRD](product/prd.md) records requirements and unresolved product decisions. The [traceability matrix](product/requirements-traceability.md) records acceptance evidence. See also the [GRC system design](architecture/grc-system-design.md), [data model](architecture/grc-data-model.md) and [threat model](architecture/grc-threat-model.md).

## Implementation log

- 2026-11-30, Amman. Added the deterministic readiness foundation and versioned in-memory registry with synthetic fixtures. [PR #3](https://github.com/laithtak/OrchestraSecAI/pull/3) · [PR #8](https://github.com/laithtak/OrchestraSecAI/pull/8)
- 2026-11-30, Amman. Proposed least-privilege CI for stacked pull requests. [PR #9](https://github.com/laithtak/OrchestraSecAI/pull/9)
- 2026-11-30, Amman. Consolidated the Alpha requirements and recorded unresolved decisions from the provisional GCC pilot roadmap. Documented the design for tenant-scoped persistence, business approval and evidence freshness. [GCC pilot roadmap](https://github.com/laithtak/OrchestraSecAI/blob/chore/aegentra-claude-autonomy/docs/product/roadmap.md)

- 2026-11-30, Amman. Delivered the PostgreSQL catalog and assessment workflow, REST API, web workspace, and local synthetic actors. [PR #11](https://github.com/laithtak/OrchestraSecAI/pull/11)
- 2026-11-30, Amman. Added independently reviewable vulnerability intelligence changes for tenant-owned CSV/JSON imports and fixed-source advisory provenance and freshness. [PR #10](https://github.com/laithtak/OrchestraSecAI/pull/10) · [PR #12](https://github.com/laithtak/OrchestraSecAI/pull/12)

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
