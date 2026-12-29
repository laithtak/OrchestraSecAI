# Engineering checkpoint

29 December 2026 · Synthetic qualification only

## What was exercised

[Production settings](https://github.com/laithtak/OrchestraSecAI/pull/55),
[report handling](https://github.com/laithtak/OrchestraSecAI/pull/57) and
[request boundaries](https://github.com/laithtak/OrchestraSecAI/pull/58) have dedicated regression tests.
[The GRC integration](https://github.com/laithtak/OrchestraSecAI/pull/56) includes risk history,
bounded DOCX table extraction, private embedding jobs and cancellable proposal jobs.
[Hosted CI](https://github.com/laithtak/OrchestraSecAI/actions/runs/52579329447)
exercised LocalStack and ClamAV with synthetic uploads. Use a separate database and Redis queue
for browser tests. Retrieval fixtures intentionally include quarantined rows without stored files.

Four local Chromium cases covered independent approval and invalidation, risk creation and
persisted scores, owner model settings and vulnerability triage. Use `APP_ENV=test`,
`MOCK_AI=true` and `GRC_AI_DEMO=true` for these synthetic cases. The latter enables
the GRC mock provider independently of the report client. See the [workflow](../.github/workflows/ci.yml)
for the full service setup, ephemeral accounts, environment and test commands.

## Release decisions and acceptance evidence

| Gate | Evidence still needed |
| --- | --- |
| Evidence operations [#25](https://github.com/laithtak/OrchestraSecAI/issues/25) | Verify private storage, residency, encryption, signature updates, retention, failure recovery and a coordinated restore against the intended deployment. |
| Catalog [#26](https://github.com/laithtak/OrchestraSecAI/issues/26) | Verify edition, rights, provenance and qualified approval before publishing real controls. |
| Retrieval [#30](https://github.com/laithtak/OrchestraSecAI/issues/30) | Measure English and Arabic retrieval and citation quality on a reviewed dataset with an approved embedding deployment. Exercise recovery after worker loss. |
| Proposals [#31](https://github.com/laithtak/OrchestraSecAI/issues/31) | Evaluate supported live models, budget enforcement and independent review through the complete proposal workflow. |
| Triage [#32](https://github.com/laithtak/OrchestraSecAI/issues/32) | Confirm provider freshness and operations against approved sources. Browser fixtures exercise synthetic data. |
| Risk and policy | Approve risk thresholds, delegation and review dates. Evidence revisions can be mapped to controls. A managed policy lifecycle and control-linked risk register remain open. |
| Reporting | The assessment CSV is a current snapshot. Historical executive reporting, evidence manifests, signing and retention need product decisions. |
| Operations | Rehearse rollback, load and recovery, review secrets and identity, and record monitoring ownership and response objectives. |

The [PRD](product/prd.md) distinguishes approved workflows from provisional enterprise requirements.
Keep regulatory labels synthetic until publication approval. Follow the
[deployment runbook](deployment-runbook.md) for environment qualification.

## Repository governance

The active [main ruleset](https://github.com/laithtak/OrchestraSecAI/rules/28821315)
requires a PR and resolved conversations and blocks deletion and force pushes. During review
it listed zero required approvals and no named required checks. Require the API and web
checks before relying on automatic enforcement. Add independent review when a reviewer is available.
