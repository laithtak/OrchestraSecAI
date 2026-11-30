# Engineering register

## Backlog

| Priority | Work | Dependency or entry condition |
| --- | --- | --- |
| P0 | [GRC foundation](https://github.com/laithtak/OrchestraSecAI/pull/3) | Review the scoring contract and CI on the parent PR. |
| P0 | [Versioned framework inventories](https://github.com/laithtak/OrchestraSecAI/issues/4) | Stacked on PR #3. |
| P0 | [Tenant-scoped assessment and evidence reviews](https://github.com/laithtak/OrchestraSecAI/issues/5) | Versioned inventory and PostgreSQL integration verification. |
| P0 | GCC framework content | Verify publisher, version, usage rights and interpretation before shipping a regulatory catalog. |
| P0 | [Tenant-owned vulnerability report import](https://github.com/laithtak/OrchestraSecAI/issues/7) | Bounded CSV/JSON intake, normalization, deduplication and tenant checks. |
| P1 | [Vulnerability advisory provenance and freshness](https://github.com/laithtak/OrchestraSecAI/issues/6) | Fixed public feeds, replayable fixtures and remediation-focused output. |
| P2 | SOC event intake and anomaly triage | Tenant-scoped event access, retention and replay fixtures. |
| P2 | Assessment authorization records and incident response cases | Verified target ownership, audit history, and explicit operational approvals. |

## Architecture decisions

| Decision | Rationale |
| --- | --- |
| GRC-001. Resolve the inventory by exact framework ID and version, then score with the existing deterministic function. | Complete inventories prevent omitted controls from inflating readiness. Exact versions keep overlapping control IDs from being mixed across editions. |
| GRC-002. Keep framework scoring in the FastAPI domain layer. | The same logic can run in hosted and customer-managed environments within the existing modular monolith. It adds no recurring service cost against the USD 500/month budget and no model dependency. |
| GRC-003. Use synthetic framework examples until source content is verified. | An internal score and test fixtures cannot establish regulatory compliance. |

## Requirements traceability

| Requirement | Implementation | Verification |
| --- | --- | --- |
| Use the complete inventory for readiness and coverage. | The registry inserts unassessed entries for missing controls. | Mixed submissions, empty submissions, and all controls excluded in `test_grc_frameworks.py`. |
| Enforce framework version and inventory integrity. | The registry validates definitions and rejects foreign or unknown controls and duplicate assessments. | Invalid definitions, duplicate versions and records, unknown versions and controls, and mismatched versions in `test_grc_frameworks.py`. |
| Derive approval and evidence freshness from trusted records. | Scoring consumes validated inputs. Tenant persistence and review authorization are tracked in issue #5. | PR #3 unit tests cover scoring semantics. Persistence and authorization verification are pending. |
| Preserve passive scanning, verified ownership, egress protections and tenant boundaries. | This increment adds an in-process GRC domain module. | Existing API suite, including lifecycle integration tests with simulated targets. |

## Implementation log

- 2026-11-30, Amman. Built the in-memory framework registry and synthetic regression suite on PR #3. The increment has no API or UI entry point. Used the repository architecture and the GCC pilot roadmap from PR #2. A standalone PRD was unavailable in the inspected repository docs.

## Testing evidence

Local verification on Python 3.12 with PostgreSQL 16, Redis 7 and mock AI:

- `ruff check src tests` passed.
- `alembic upgrade head` applied revisions 001 through 003 to a fresh test database.
- `pytest -q -rs` passed all 250 API tests, including 13 registry cases, with zero skips.
- `npm run lint` and `npm run build` passed.
