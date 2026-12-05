# OrchestraSecAI product requirements

The Alpha and Beta assignments define the requirements in their respective **Approved requirements** sections. The original complete PRD was unavailable in the inspected repository history. The GCC pilot roadmap and the December 2026 MVP completion assignment supply context for items marked **Provisional**. Their scope and acceptance need product review. The [requirements traceability matrix](requirements-traceability.md) records current implementation and verification.

## Product outcome

A Saudi or GCC organization can assess its controls against a pinned framework version, register and map evidence, record a human approval, and see how expiring or superseding evidence affects readiness. The workflow works on both SaaS and customer-managed deployments using the existing FastAPI, Next.js, PostgreSQL, Redis, ARQ and LangGraph stack. The target operating infrastructure budget is under USD 500 per month with a solo-founder delivery model. The Alpha uses the existing services and a synthetic demonstration framework.

| Actor | Alpha workflow |
| --- | --- |
| Organization analyst | Select a framework version, create an assessment, register evidence, link a revision to a control, and submit a conclusion. |
| Authorized reviewer or approver | Review a submitted conclusion and its evidence, record a decision, and approve conclusions within the actor's grants. |
| Organization compliance reader | View readiness, coverage, gap details and remediation from stored records. Review history requires the audit permission. |
| Infrastructure operator | Operate the stack. Organization-level approval authority follows an explicit business grant. |

## Alpha approved requirements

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

## Beta approved requirements

The commercial MVP combines GRC and vulnerability intelligence in the existing application. Saudi Arabia and the GCC are the initial markets. The operating model remains a solo founder, SaaS and customer-managed private deployments, and an infrastructure budget under USD 500 per month. English and Arabic interfaces, including RTL, and both open-weight and enterprise API models are product requirements. SOC, anomaly detection, authorized assessments and controlled response remain future product areas.

| ID | Requirement | Acceptance |
| --- | --- | --- |
| BETA-01 | Integrate and release the Alpha foundation. | Review the latest diffs and hosted CI for PRs #9, #3, #8, #11, #10 and #12. Preserve the specified dependency order, reconcile both Alembic branches before combining them, verify fresh and both sequential upgrades converge, and record combined API and browser evidence for a reproducible v0.2.0-alpha release. |
| BETA-02 | Ingest, version and serve evidence artifacts securely. | Release with PDF, DOCX, TXT, CSV and JSON support. Configure upload bounds initially at 50 MB, enforce tenant-scoped S3-compatible storage, calculate SHA-256 on the server, quarantine uploads pending type and malware checks, and bound parsing. Authorization covers authorized downloads and previews. Classification, provenance, retention, freshness, expiry and supersession remain auditable. Document storage, consistency, backup, recovery and deletion. |
| BETA-03 | Publish immutable, referenced regulatory framework versions. | Capture source hash, publisher, jurisdiction, framework edition and date. Version hierarchical control identifiers, applicability rules, evidence requirements and page or section references. Require human publication review and support version comparison. Use synthetic content until real content and rights are verified. |
| BETA-04 | Index and retrieve document evidence with end-to-end lineage. | Preserve source structure and page-aware chunks. Extract tables and OCR where supported, classify documents, detect language, and support reprocessing and failure recovery. Combine PostgreSQL full-text and pgvector retrieval through a provider-independent embedding interface with tenant, revision, framework and control filtering. Each citation traces to artifact identity, revision, location and integrity hash. |
| BETA-05 | Provide per-organization model and inference governance. | Select a model by use case across OpenAI-compatible, Anthropic, Ollama, vLLM and mock adapters with extensibility for later providers. Validate structured output, record model and prompt versions, measure token/cost usage, bound execution, enforce budget and classification, and restrict outbound destinations. A private-only policy prohibits external requests and fallback. Credentials stay in server-side secret management. |
| BETA-06 | Produce bounded, cited AI proposals for GRC. | Use constrained LangGraph tools to interpret controls, classify and map evidence, assess sufficiency, propose status, identify risk and draft remediation and reports. Persist durable job states with audit, cancellation and execution budgets. Include framework and control identifiers, edition, evidence, citations, rationale, missing and contradictory evidence signals, uncertainty, model and prompt versions, and time. Independent human review and deterministic readiness remain authoritative. |
| BETA-07 | Deliver the AI and document workflow in the bilingual web workspace. | Exercise upload, processing status, preview, control exploration, mapped evidence and citation inspection, proposal correction and human review, gap/remediation views, model settings and actual usage from live APIs. Label synthetic context and proposals, and verify Arabic RTL. |
| BETA-08 | Establish repeatable retrieval, inference and security evaluation. | Report per-model results for labeled retrieval, mapping, citation and assessment cases, unsupported claims, abstention, schema validity, both languages, latency and cost. Separately exercise document safety, malicious instructions in content, tenant isolation, unauthorized tool attempts, private-only policy and stale evidence invalidation. |
| BETA-09 | Integrate vulnerability intelligence into remediation workflows. | Surface tenant-owned deduplicated findings, linked assets, provenance/freshness, CVSS and EPSS where available, CISA KEV membership, business criticality and remediation. Allow read-only candidate associations with GRC gaps. An association requires evidence and authorized review to become a regulatory conclusion. |
| BETA-10 | Demonstrate the combined user workflow with repeatable checks. | Authenticate separate actors, upload and process evidence, retrieve and approve cited proposals, calculate readiness, import and enrich findings using fixtures, associate a candidate gap and draft remediation, supersede evidence, and exercise cross-tenant isolation throughout. Run migrations, Ruff, API tests, web lint/typecheck/build and browser tests. Evaluate a supported local model and a commercial provider where hardware and credentials exist. |

## Beta engineering defaults

- The delivery sequence is Alpha integration and stabilization, followed by document, regulatory and AI workstreams that share explicit data contracts. Beta changes go through new reviewable pull requests. Merge approval for the named Alpha pull requests applies only to those changes.
- Use synthetic regulatory documents and evidence fixtures for evaluation. NCA ECC-2:2024 is the intended first regulatory edition pending verification and qualified review.
- The initial upload size is configurable with a 50 MB starting limit. The Alpha evidence lifetime of 90 days is a provisional default that must become configurable. Retention and evidence freshness are separate settings.
- Use current services wherever feasible and introduce storage or processing dependencies only to meet the approved document requirements. Model compatibility, qualification and observed cost are distinct.

## Provisional requirements and open product decisions

The following reconstructed commercial MVP requirements are provisional. The engineering team may implement small reviewable slices, but the product owner must confirm policy, authority, and release criteria before representing them as approved product commitments.

| ID | Provisional requirement | Acceptance to confirm |
| --- | --- | --- |
| MVP-RISK-01 | Enterprise risk register with organization, asset, assessment and control associations. | Identify risk owner, likelihood, impact, inherent and residual score, treatment, due date, history and tenant boundary. Confirm scoring scale and thresholds. |
| MVP-RISK-02 | Explicit risk acceptance. | Only designated business authority can accept a risk, with rationale, expiry, revocation and audit history. Confirm delegation and separation of duties. |
| MVP-REPORT-01 | Executive compliance dashboard. | Derive readiness, coverage, gaps, risk exposure and vulnerability remediation from persisted versioned records with as-of timestamps. Confirm denominator and aggregation policy. |
| MVP-REPORT-02 | Audit-ready evidence and assessment exports. | Export versioned assessment results and evidence provenance manifests in CSV and PDF where appropriate. Preserve source hashes, revision, reviewer and missing-evidence labels. Confirm signing and retention. |
| MVP-POLICY-01 | Organization policy management. | Version policies, ownership, approval and review dates and link them to applicable controls. Confirm whether document authoring or import is in scope. |
| MVP-ASSIST-01 | Cited compliance assistant. | Answer only within authorized, current tenant and framework material, show sources and uncertainty, and abstain when evidence is insufficient. Confirm approved use cases and review path. |
| MVP-SCHED-01 | Scheduled reassessment. | Record an approved schedule, trigger bounded reassessment jobs, notify owners and retain run history. Confirm cadence and notification channels. |
| MVP-ID-01 | Enterprise identity and security. | Confirm MFA, OIDC/SSO, role provisioning, session controls, audit integrity, secrets, isolation and incident procedures for both deployment modes. |
| MVP-OPS-01 | SaaS and customer-managed operations. | Document residency, backup/restore, recovery objectives, deployment, upgrades, rollback, monitoring and cost within the operating budget. Confirm region and objectives. |
| MVP-AI-01 | AI quality and security gates. | Version data and prompts, measure mapping/citation/assessment accuracy, abstention, validity, latency, cost and adversarial isolation in English and Arabic. Confirm thresholds and independent review. |

The completion assignment proposes provisional release gates of mapping precision at least 90%, mapping recall at least 85%, citation precision at least 95%, reviewer agreement at least 90%, structured output validity at least 99.5% after bounded retries, unsupported regulatory claims at most 2%, and zero unauthorized execution or cross-tenant leakage. These thresholds need a reviewed dataset, sample-size policy, model versions and qualified regulatory assessment before release decisions use them.

| Area | Roadmap context | Decision needed |
| --- | --- | --- |
| Regulatory content | Start with Saudi and GCC compliance workflows, with regulatory framework provenance and content permissions. | Choose the first approved framework editions, authorized source text and interpretation owner. |
| Evidence | The roadmap proposes safe upload or import, hashes, provenance and review. | The Beta assignment defines initial file types and the adjustable 50 MB limit. Confirm permitted classifications, residency, storage region and operational retention before enabling uploads in real environments. |
| Evidence freshness | The Alpha must handle expiry and supersession. | Confirm production default age limits, framework-specific overrides, the policy owner and recovery behavior for anomalous source dates. |
| Business approval | Approval authority is separate from infrastructure administration. | Confirm production assignment, delegation and revocation policy, separation of duties and any reviewer quorum. |
| Historical reporting | Historical assessments must preserve framework identities and review provenance. | Confirm requirements for as-of scoring, signed reports, evidence exports and regulatory retention. |
| AI and connectors | The roadmap proposes cited, advisory-only mapping and read-only evidence connectors. | Define consent, approved destinations by data classification, independent quality gates and the licensed evaluation corpus. |
| Risk and executive views | The roadmap proposes risk treatment, leadership reporting and export. Remediation is required for Alpha. | Confirm risk appetite, workflow and reporting format for the broader pilot. |
| AI economics | Beta requires model budgets and token/cost accounting. | Decide tenant defaults, currency, contract pricing, cost attribution and minimum production model qualification. |
| Deployment and language | The initial markets are Saudi Arabia and the GCC, with SaaS and customer-managed delivery. | Confirm exact hosting regions, residency and backup objectives, accessibility targets, and Arabic terminology review. |
