# GRC Platform Alpha product requirements

The Alpha assignment defines the requirements marked **Required**. The original complete PRD was unavailable in the inspected repository history. The GCC pilot roadmap supplies the context for items marked **Provisional**. The acceptance checks for each requirement live in the [requirements traceability matrix](requirements-traceability.md). [GCC pilot roadmap](https://github.com/laithtak/OrchestraSecAI/blob/chore/aegentra-claude-autonomy/docs/product/roadmap.md)

## Product outcome

A Saudi or GCC organization can assess its controls against a pinned framework version, register and map evidence, record a human approval, and see how expiring or superseding evidence affects readiness. The workflow works on both SaaS and customer-managed deployments using the existing FastAPI, Next.js, PostgreSQL, Redis, ARQ and LangGraph stack. The target operating infrastructure budget is under USD 500 per month with a solo-founder delivery model. The Alpha uses the existing services and a synthetic demonstration framework.

| Actor | Alpha workflow |
| --- | --- |
| Organization analyst | Select a framework version, create an assessment, register evidence, link a revision to a control, and submit a conclusion. |
| Authorized reviewer or approver | Review a submitted conclusion and its evidence, record a decision, and approve conclusions within the actor's grants. |
| Organization compliance reader | View readiness, coverage, gap details and remediation from stored records. Review history requires the audit permission. |
| Infrastructure operator | Operate the stack. Organization-level approval authority follows an explicit business grant. |

## Required

| ID | Requirement | Acceptance |
| --- | --- | --- |
| GRC-01 | Persist framework identity, immutable version and complete version-specific inventory. | An assessment pins one published version. Two versions may reuse a control identifier and maintain distinct definitions. Invalid versions and foreign control identifiers are rejected. |
| GRC-02 | Persist organization-owned runs, control conclusions, applicability, evidence and remediation. | An authorized user creates and retrieves an assessment. The database enforces relationships across tenant, run and version boundaries. |
| GRC-03 | Register evidence with provenance, revisions and control mappings. | An evidence revision can support several controls. A later revision preserves previous metadata and invalidates pending or approved reliance on superseded material according to the freshness policy. |
| GRC-04 | Enforce tenant isolation, granular permissions and authorized human approval. | The server establishes organization and actor from the authenticated context, validates permissions, stores review history, and handles concurrent decisions consistently. |
| GRC-05 | Compute coverage, readiness and gaps from the exact full inventory. | Missing and stale evidence cannot improve the score. An approved exclusion is the only path to an inapplicable result. An empty applicable set yields an undefined score. |
| GRC-06 | Expose a typed, documented REST API with bounded listing endpoints. | Framework discovery, assessment creation, evidence and review, readiness and gaps work through FastAPI/OpenAPI with validated inputs and consistent authorization errors. |
| GRC-07 | Deliver the complete GRC workflow in the existing web app. | Authenticated users complete the workflow using live API results, including the control browser, evidence mapping, human review, readiness, gaps, assessment history and remediation overview. The UI handles loading, errors, empty results and authorization restrictions. Interface strings support Arabic and English localization, with a path to RTL layout. |
| GRC-08 | Label synthetic content and internal metrics as demonstrations. | The catalog and assessment views distinguish the synthetic framework from any official regulatory catalog or attestation. |
| GRC-09 | Produce reproducible engineering verification and reviewable changes. | Apply migrations to PostgreSQL, run the full API suite with Redis, lint with Ruff, lint and type-check the web app, build for production, and exercise a browser flow if supported. Record local and GitHub CI results separately. |
| SEC-01 | Preserve existing scanner security boundaries. | Scanner authorization, verified target ownership, tenant isolation, SSRF controls and passive defaults continue to pass their regression suites. |
| VI-01 | Import tenant-owned vulnerability reports independently of GRC persistence. | Bounded CSV and JSON input produces normalized, asset-linked findings with provenance and deduplication within the tenant. Synthetic invalid input and tenant isolation cases are covered. [Issue #7](https://github.com/laithtak/OrchestraSecAI/issues/7) |
| VI-02 | Track advisory provenance and freshness after report import is validated. | Approved public sources use bounded refresh policies and replayable verification fixtures. [Issue #6](https://github.com/laithtak/OrchestraSecAI/issues/6) |

The Alpha does not include real infrastructure assessments, autonomous penetration testing, unrestricted security agents, or changes to production infrastructure. Main-branch integration requires explicit approval.

## Provisional requirements and open product decisions

| Area | Roadmap context | Decision needed |
| --- | --- | --- |
| Regulatory content | Start with Saudi and GCC compliance workflows, with regulatory framework provenance and content permissions. | Choose the first approved framework editions, authorized source text and interpretation owner. |
| Evidence | The roadmap proposes safe upload or import, hashes, provenance and review. | Confirm permitted file types and sizes, retention, storage and data residency before enabling uploads. |
| Evidence freshness | The Alpha must handle expiry and supersession. | Confirm production default age limits, framework-specific overrides, the policy owner and recovery behavior for anomalous source dates. |
| Business approval | Approval authority is separate from infrastructure administration. | Confirm production assignment, delegation and revocation policy, separation of duties and any reviewer quorum. |
| Historical reporting | Historical assessments must preserve framework identities and review provenance. | Confirm requirements for as-of scoring, signed reports, evidence exports and regulatory retention. |
| AI and connectors | The roadmap proposes cited, advisory-only mapping and read-only evidence connectors. | Define consent, data routing, quality gates and which integrations enter a later milestone. |
| Risk and executive views | The roadmap proposes risk treatment, leadership reporting and export. Remediation is required for Alpha. | Confirm risk appetite, workflow and reporting format for the broader pilot. |
| Deployment and language | The initial markets are Saudi Arabia and the GCC, with SaaS and customer-managed delivery. | Confirm exact hosting regions, residency and backup objectives, accessibility targets, and Arabic terminology review. |
