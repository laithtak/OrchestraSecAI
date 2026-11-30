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
3. Submit a conclusion with exact evidence revision references. Require a rationale for an applicability exclusion. A subsequent conclusion requires its own review.
4. Record human review against the exact current conclusion. Serialize review, conclusion and evidence mutations under a common assessment lock so concurrent changes have predictable ordering.
5. Read the pinned inventory and derive current effective statuses for readiness and gaps. Evidence is current when every mapped revision is the latest revision for its evidence record and the server clock precedes expiry. An evidence-backed conclusion requires mapped evidence to count as validated. The provisional Alpha lifetime is 90 days from server registration.
6. Calculate readiness from compliant controls plus half credit for partially compliant controls, divided by applicable controls. Calculate coverage from applicable controls with a validated compliant, partial or non-compliant conclusion. Missing and unapproved conclusions stay unassessed. An approved conclusion with stale evidence becomes insufficient evidence. An approved non-applicability decision removes a control from the denominator. An empty applicable inventory yields an undefined readiness and coverage percentage.

The Alpha presents readiness at query time. Retained catalog, evidence and review records preserve the inputs needed to reproduce historical decisions. An as-of reporting API requires a product decision about historical scoring policy and exports.

## Operational design

Use the existing PostgreSQL backup and deployment topology for SaaS and customer-managed installations. The Alpha introduces no additional services or recurring infrastructure spend. The assessment workspace registers bounded metadata such as a title, source and description. Treat source text as untrusted data without dereferencing it. File storage, regulatory content licensing, production evidence retention and tenancy policies remain decisions for the pilot.

Each implementation branch uses a disposable PostgreSQL and Redis environment for automated checks. Integrate the foundation PR and its versioned-registry follow-up in order after approval, then retarget the stacked Alpha PR to the integrated base. Coordinate revision lineage with the separate vulnerability import branch before integrating both.
