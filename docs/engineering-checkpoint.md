# Engineering checkpoint

Updated 2026-12-01, Asia/Amman. This file records current remote work so a restored session can continue without repeating Alpha implementation.

## Integrated baseline

Main `e278a118ea45299669f5b5164407534f23978052` contains merged PRs #9, #3, #8, #10, #11 and #12. Hosted CI passed at [run 46504720548](https://github.com/laithtak/OrchestraSecAI/actions/runs/46504720548). Main includes the upload transaction release and advisory per-CVE projection resource fixes. The annotated `v0.2.0-alpha` tag points to that main commit. The reconciled Alpha Alembic lineage has one head. No Beta branch has been merged or deployed.

## Current Beta branches

| Branch and PR | Tested head | Evidence and next action |
| --- | --- | --- |
| `feat/grc-evidence-artifacts`, [#14](https://github.com/laithtak/OrchestraSecAI/pull/14) | `a1b4628` | Hosted API and web CI passed at [run 46600372785](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600372785), including fresh migration and PostgreSQL pytest. Private storage and malware scanning are required before upload. Review storage reconciliation and retention before merge. |
| `feat/grc-beta-model-gateway`, [#15](https://github.com/laithtak/OrchestraSecAI/pull/15) | `86fca07` | Hosted API and web CI passed at [run 46600023395](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600023395); 25 focused gateway unit tests passed locally. No live provider call has run. |
| `feat/grc-beta-vulnerability-ui`, [#16](https://github.com/laithtak/OrchestraSecAI/pull/16) | `dee6893` | Hosted API and web CI passed at [run 46600385563](https://github.com/laithtak/OrchestraSecAI/actions/runs/46600385563). Complete a live browser import and advisory workflow before merge. |
| `feat/grc-beta-artifact-web`, [#17](https://github.com/laithtak/OrchestraSecAI/pull/17) | `3ae902b` | Stacked on #14. Local web lint and typecheck passed. Hosted CI pending; artifact Playwright case needs private object storage and scanner. |
| `feat/grc-catalog-governance`, [#18](https://github.com/laithtak/OrchestraSecAI/pull/18) | `f7d5b62` | Tenant-scoped synthetic catalog draft/publication API, migration and focused tests. Local Ruff/compile passed; hosted PostgreSQL CI pending. Its independent migration and #14's migration both follow revision 006, so reconcile lineage before merging both. |
| `feat/grc-beta-retrieval-eval`, [#19](https://github.com/laithtak/OrchestraSecAI/pull/19) | `924228a` before this checkpoint | Stacked on #14. Local Ruff and four evaluation unit tests passed. Hosted PostgreSQL evaluation pending. |
| `feat/grc-beta-ai-settings-web`, [#20](https://github.com/laithtak/OrchestraSecAI/pull/20) | `9c1cf19` | Stacked on #15. Local lint, typecheck and Playwright test discovery passed. Hosted CI pending; browser scenario unexecuted. |

Further independent work is in progress on artifact retention and durable upload reconciliation, pgvector hybrid retrieval, cited proposal persistence, and adversarial gateway testing. The original recovered worktrees are preserved.

## Current blockers and limits

The restored cloud environment has no managed Docker socket, so database-backed tests run in hosted CI. No object storage, ClamAV socket, external model credentials or licensed regulatory corpus is configured here. Tests use synthetic data and injected services. Real regulatory ingestion needs publisher rights and expert content review. No production deployment or Beta merge is authorized.

## Next executable action

Inspect the latest hosted CI for #17 through #20, fix failing heads, then verify the retention, vector, and proposal branches. Build an integration branch to reconcile all Beta migration heads and run combined API/browser acceptance before requesting merge approval. Keep drafts small and update this checkpoint at each pushed milestone.
