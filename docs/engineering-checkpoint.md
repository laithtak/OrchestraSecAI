# Engineering checkpoint

Updated 2026-12-01, Asia/Amman.

## Integrated baseline

Main is `e278a118ea45299669f5b5164407534f23978052`; Alpha PRs #9, #3, #8, #10, #11 and #12 are merged. Hosted [main CI](https://github.com/laithtak/OrchestraSecAI/actions/runs/46504720548) passed, including the resource-exhaustion fixes and reconciled Alembic lineage. The annotated `v0.2.0-alpha` tag points to this commit. No Beta feature has been merged or deployed.

## Beta review heads

All listed heads have successful hosted API and web CI. They remain drafts and retain their separate review history.

| Work | PR | Head | Hosted CI |
| --- | --- | --- | --- |
| Evidence upload, quarantine and extraction | [#14](https://github.com/laithtak/OrchestraSecAI/pull/14) | `a1b4628` | [46600372785](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600372785) |
| Model gateway policy and budgets | [#15](https://github.com/laithtak/OrchestraSecAI/pull/15) | `86fca07` | [46600023395](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600023395) |
| Vulnerability intelligence UI | [#16](https://github.com/laithtak/OrchestraSecAI/pull/16) | `dee6893` | [46600385563](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600385563) |
| Artifact UI | [#17](https://github.com/laithtak/OrchestraSecAI/pull/17) | `de1fee5` | [46601866011](https://github.com/laithtak/OrchestraSecAI/actions/runs/46601866011) |
| Tenant synthetic catalog publication | [#18](https://github.com/laithtak/OrchestraSecAI/pull/18) | `f7d5b62` | [46600946789](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600946789) |
| Bilingual retrieval evaluation | [#19](https://github.com/laithtak/OrchestraSecAI/pull/19) | `a6655d9` | [46601406533](https://github.com/laithtak/OrchestraSecAI/actions/runs/46601406533) |
| AI settings UI | [#20](https://github.com/laithtak/OrchestraSecAI/pull/20) | `9c1cf19` | [46601126542](https://github.com/laithtak/OrchestraSecAI/actions/runs/46601126542) |
| Gateway adversarial tests and SSRF hardening | [#21](https://github.com/laithtak/OrchestraSecAI/pull/21) | `eaa095e` | [46601664187](https://github.com/laithtak/OrchestraSecAI/actions/runs/46601664187) |
| pgvector hybrid retrieval | [#22](https://github.com/laithtak/OrchestraSecAI/pull/22) | `8e24f48` | [46602111163](https://github.com/laithtak/OrchestraSecAI/actions/runs/46602111163) |
| Cited advisory assessment proposals | [#23](https://github.com/laithtak/OrchestraSecAI/pull/23) | `5dfe180` | [46602095544](https://github.com/laithtak/OrchestraSecAI/actions/runs/46602095544) |
| Retention and orphan reconciliation | [#27](https://github.com/laithtak/OrchestraSecAI/pull/27) | `5ff31ba` | [46602082360](https://github.com/laithtak/OrchestraSecAI/actions/runs/46602082360) |

## Current task

Branch `integration/grc-beta-rehearsal` in `/workspace/work/osc-beta-integration` combines the current feature heads. It adds a DDL-free `009_grc_beta_integration` Alembic merge point above catalog 007 and artifact retention, vector and proposal 008 heads. Local Ruff passed, Alembic reports one head, 48 focused gateway/adversarial/evaluation tests passed, web lint and typecheck passed, and Playwright discovered the three named projects. The integration branch has not yet been pushed; its hosted database and browser CI has not run.

## Remaining gates

The restored cloud environment has no PostgreSQL/Docker socket, private object store, ClamAV socket, live model credentials or licensed regulatory corpus. Database-backed integration must run in hosted CI. The artifact and AI browser scenarios need deployment-backed fixtures and have not run. Synthetic catalog publication does not authorize real regulatory content. See [integration issue #24](https://github.com/laithtak/OrchestraSecAI/issues/24), [deployment issue #25](https://github.com/laithtak/OrchestraSecAI/issues/25) and [content issue #26](https://github.com/laithtak/OrchestraSecAI/issues/26).

## Next executable action

Commit and push the integration branch, run hosted CI on its exact head, fix combined migration or app failures, and record the result. Then review exact integration diff and request the user's approval before any Beta merge or production deployment.
