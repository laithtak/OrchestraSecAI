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

Draft [integration PR #28](https://github.com/laithtak/OrchestraSecAI/pull/28) combines the current feature heads. It adds a DDL-free `009_grc_beta_integration` Alembic merge point above catalog 007 and artifact retention, vector and proposal 008 heads. Hosted [run 46606235604](https://github.com/laithtak/OrchestraSecAI/actions/runs/46606235604) passed on `32c5284`: 361 API tests, one GRC browser test, and web lint/typecheck/build. Its disposable PostgreSQL rehearsal upgraded fresh, artifact-first, catalog-first and vector-first databases to the single 009 head; all four had equivalent 327-column schemas, constraints and indexes. Local Ruff and Alembic single-head checks passed. This is a review branch only; main remains at the Alpha baseline.

Draft [proposal frontend PR #29](https://github.com/laithtak/OrchestraSecAI/pull/29) adds bilingual live proposal generation/history and citation inspection. Hosted [run 46605214775](https://github.com/laithtak/OrchestraSecAI/actions/runs/46605214775) passed on `a43b42a`. Draft [vulnerability triage API PR #33](https://github.com/laithtak/OrchestraSecAI/pull/33) adds business criticality, remediation and candidate GRC gap APIs. Hosted [run 46605390456](https://github.com/laithtak/OrchestraSecAI/actions/runs/46605390456) passed on `aad0c3a`. Draft [vulnerability triage UI PR #34](https://github.com/laithtak/OrchestraSecAI/pull/34) adds asset prioritization, remediation editing and candidate gap linking on top of PR #28; local web lint, typecheck and build passed on `4b9f958`, and hosted [run 46606808148](https://github.com/laithtak/OrchestraSecAI/actions/runs/46606808148) passed. PR #33 is required for this UI's live API calls. These additions are not yet included in PR #28.

Draft [expanded integration PR #35](https://github.com/laithtak/OrchestraSecAI/pull/35) combines #29, #33 and #34 on top of #28 and sequences the triage migration after the 009 merge head. Hosted [run 46607173604](https://github.com/laithtak/OrchestraSecAI/actions/runs/46607173604) passed on `bee76c9`: 364 API tests, one GRC browser test and web checks. Fresh, artifact-first, catalog-first and vector-first disposable PostgreSQL paths converged on the single 010 head with equivalent 352-column schemas, constraints and indexes. Draft [language-hint PR #36](https://github.com/laithtak/OrchestraSecAI/pull/36) stacks on #35. Hosted [run 46607723791](https://github.com/laithtak/OrchestraSecAI/actions/runs/46607723791) passed on `ff9a517`: 366 API tests, one browser test, web checks and four paths converging to 011. Draft [OCR PR #37](https://github.com/laithtak/OrchestraSecAI/pull/37) stacks on #36; six focused local tests, Ruff and a real image-only PDF smoke run through the resource-limited parser passed on `7b58eec`, while hosted CI is pending. Draft [CSV structure PR #38](https://github.com/laithtak/OrchestraSecAI/pull/38) stacks on #37; eight focused local tests, Ruff and Alembic single-head checks passed on `2564581`, while hosted CI is pending. No Beta branch has been merged into main.

## Remaining gates

The restored cloud environment has no PostgreSQL/Docker socket, private object store, ClamAV socket, live model credentials or licensed regulatory corpus. Database-backed integration must run in hosted CI. The artifact and AI browser scenarios need deployment-backed fixtures and have not run. Synthetic catalog publication does not authorize real regulatory content. See [integration issue #24](https://github.com/laithtak/OrchestraSecAI/issues/24), [deployment issue #25](https://github.com/laithtak/OrchestraSecAI/issues/25) and [content issue #26](https://github.com/laithtak/OrchestraSecAI/issues/26).

## Next executable action

Verify PR #37 and #38 hosted CI, then continue issue #30 with configured embedding generation, source-aware DOCX table structure and model-specific evaluation. Continue issue #31 with bounded durable AI workflows and inspection/correction of candidate mappings. Qualify live object storage, ClamAV, Arabic OCR language data and provider fixtures under issue #25. Request the user's approval before any Beta merge to main or production deployment.
