# Alpha requirements traceability

The matrix records expected verification and separates evidence already available on the foundation branch from Alpha checks that require the integrated implementation. Update the [engineering register](../engineering-register.md) with test commands, results and pull requests as work lands.

| Requirement | Implementation boundary | Acceptance evidence |
| --- | --- | --- |
| [GRC-01](prd.md#required) | Framework catalog, published versions, version-specific inventory and assessment version reference. | Domain baseline on [PR #8](https://github.com/laithtak/OrchestraSecAI/pull/8). Alpha requires PostgreSQL coverage for seeding, versioned reads, immutable catalog records, unknown versions and controls, and version consistency across references. |
| GRC-02 | Tenant-owned assessment runs, control data and remediation. | PostgreSQL and API tests create and read a run. Reject duplicate identities and cross-tenant, cross-run and cross-version relationships. Exercise remediation write and read access. |
| GRC-03 | Evidence identity, revision history, provenance and mappings. | Register and map evidence, supersede a revision and retrieve its retained history. Verify that expired, superseded and absent revisions affect coverage. |
| GRC-04 | Authenticated tenant context, GRC grants and append-only review history. | Deny cross-tenant reads and writes, unauthorized review and approval, forged authority fields and competing decisions. Verify review history for the permitted role. |
| GRC-05 | Server-derived effective statuses and complete-inventory scoring. | Domain baseline on [PR #3](https://github.com/laithtak/OrchestraSecAI/pull/3) and [PR #8](https://github.com/laithtak/OrchestraSecAI/pull/8). Alpha requires API tests for approval, missing rows, expiration, supersession, all-excluded inventory and score/gap agreement. |
| GRC-06 | FastAPI request and response models, error behavior, pagination and OpenAPI. | Full workflow via authenticated HTTP without a web client. Verify invalid IDs, malformed body, missing permission, list bounds and schema generation. |
| GRC-07 | Next.js GRC navigation, control workspace, assessments and remediation. | Browser exercise creates a run, registers and maps evidence, submits, switches reviewer identity, approves, renders the backend score and gaps, supersedes evidence and verifies the changed display. Record browser environment and result. |
| GRC-08 | Synthetic seed catalog and demonstration labels in web views. | Check catalog and readiness labels using a seeded synthetic assessment. |
| GRC-09 | Alembic, local checks, GitHub CI and reviewed integration sequence. | Record migration and full API results with PostgreSQL and Redis, Ruff, web lint, type checking, build and browser result. Record GitHub CI by PR and commit SHA. |
| SEC-01 | Existing scanner authorization, transport and lifecycle. | Rerun full API regression against PostgreSQL and Redis using simulated targets. |
| VI-01 | Independent import parser, provenance and asset association. | Synthetic CSV and JSON fixtures, malformed and oversized payload rejection, repeated import, and cross-tenant isolation [Issue #7](https://github.com/laithtak/OrchestraSecAI/issues/7). |
| VI-02 | Public advisory metadata ingestion and freshness. | Replay source fixtures, verify provenance, fetch bounds, stale snapshots and feed failure behavior [Issue #6](https://github.com/laithtak/OrchestraSecAI/issues/6). |

## Primary workflow fixture

Use a synthetic framework with at least two applicable controls, distinct organization accounts, an analyst and an authorized reviewer in the first organization, and a second organization for negative requests. Create the first run, map an evidence revision to one control, then submit and approve a compliant conclusion. With exactly two controls and one current approved compliant conclusion, aggregate readiness and coverage are both 50 percent. Supersede or expire the supporting revision. Readiness and coverage fall to zero percent if the second control remains unassessed. Attempts to read or change the first organization's run, evidence or mappings from the second organization fail.
