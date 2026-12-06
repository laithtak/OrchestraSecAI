# Engineering checkpoint

Updated 2026-12-05, Asia/Amman.

## Integrated baseline

Main is `afcbfede3ed725035f5c84783545de8faa3c7e87`. The Alpha release is tagged `v0.2.0-alpha`. The Beta evidence, synthetic catalog, model gateway, cited proposals, hybrid retrieval, bounded OCR and language hints, CSV row structure, and vulnerability triage branches have been merged. There are no open pull requests at this checkpoint. [Main CI 46865424084](https://github.com/laithtak/OrchestraSecAI/actions/runs/46865424084) passed its API and web jobs. The API job includes PostgreSQL and Redis tests, four fresh/staged migration paths and the GRC browser regression. The web job includes lint, type checking and production build.

The integrated application remains a development and review baseline. The [requirements matrix](product/requirements-traceability.md#current-implementation-matrix-2026-12-05) records scope and evidence. Synthetic framework labels remain mandatory. No production deployment or real regulatory publication is qualified.

## Remaining release gates

- [#25](https://github.com/laithtak/OrchestraSecAI/issues/25) requires private object storage, ClamAV, artifact browser acceptance, retention and backup/restore qualification.
- [#26](https://github.com/laithtak/OrchestraSecAI/issues/26) requires NCA ECC-2:2024 source provenance, usage rights and qualified human review.
- [#30](https://github.com/laithtak/OrchestraSecAI/issues/30) requires configured embeddings, processing recovery, DOCX structure and measured bilingual retrieval.
- [#31](https://github.com/laithtak/OrchestraSecAI/issues/31) requires durable bounded GRC workflows and AI browser acceptance.
- [#32](https://github.com/laithtak/OrchestraSecAI/issues/32) requires complete vulnerability browser acceptance. Nine PostgreSQL import/triage tests and a local synthetic browser check of import, inventory, criticality and remediation passed on December 5. Candidate-gap and advisory browser coverage remains.
- Provisional enterprise risk, executive reporting, policy, assistant, schedule, identity, deployment and AI quality requirements need product review and implementation. See [PRD](product/prd.md#provisional-requirements-and-open-product-decisions).

## Repository governance

The GitHub integration returned HTTP 403 when reading the main branch protection configuration. Its current settings are unverified. Recommend requiring pull requests, one independent approval, successful API and web jobs on the exact head, resolved conversations, and no direct pushes to main. Repository administrators should verify and apply those settings after review. Do not infer that a passing CI run implies branch protection is enforced.

## Next integration checkpoint

Review new changes independently before merging. Rerun the full API suite, migrations, web checks and browser workflows on the combined head. Preserve the original synthetic fixtures and tenant/security boundaries while qualifying deployment-backed services. Do not tag v0.3.0-beta or claim production readiness until the release gates above are satisfied.
