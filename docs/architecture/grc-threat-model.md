# GRC Alpha threat model

The GRC workflow handles organization compliance conclusions, evidence provenance, human approvals and remediation records. A breach of tenant isolation can expose internal control gaps. An unauthorized approval or an incorrect freshness decision can produce misleading readiness.

## Trust boundaries

- Browser and API clients submit untrusted content. FastAPI authenticates the active database user and determines organization and grants. Server-side authorization applies even when a UI control is hidden.
- Application transactions bind tenant, assessment and framework version across references. PostgreSQL constraints reject inconsistent relationships.
- Evidence source text is display data. The Alpha metadata registration path has no file ingestion or URL fetch.
- Reviewers can submit decisions within their business grants. Readiness derives from persisted conclusions, human decisions, evidence revisions and server time.
- Pull-request jobs run untrusted branch code with disposable dependencies and read-only repository permissions. Production deployments and secrets stay outside PR verification.

## Controls and verification

| Threat | Required control | Verification |
| --- | --- | --- |
| Tenant A obtains Tenant B's records or infers their existence. | Scope every tenant resource read and mutation to the authenticated organization. Reject foreign references across records and return equivalent missing and out-of-scope responses. | Negative API requests for assessment, evidence, mapping, review, remediation and history. Test database rejection of inconsistent composite references. |
| A client supplies a tenant, approval flag, evidence freshness or reviewer identity. | Restrict input schemas to user-proposable fields. Derive tenant, actor and authority from trusted records. | Submit forbidden fields to the appropriate endpoints and verify failure and lack of mutation. |
| An infrastructure administrator or author approves a conclusion without authority. | Require distinct review and approval permissions. Exclude the administrator role from both and prevent self-review. | Exercise organization owner, administrator, analyst and viewer roles. Verify denied review or approval leaves history unchanged. |
| Two writes race to review or change the current evidence or conclusion. | Serialize assessment mutations, resolve current state under the lock, and tie review to an immutable conclusion revision. | Launch competing reviews and test a stale review after evidence or conclusion supersession. Verify there is one effective result. |
| A stale or superseded revision continues to support compliance. | Derive freshness on the server from the latest revision identity and expiry. Recompute aggregate and per-control status together. | Score before and after supersession or expiry. Test stale evidence at review time and a missing evidence mapping. |
| An omitted control, forged exclusion or wrong edition inflates readiness. | Enumerate the complete immutable inventory and gate applicability exclusions on an authorized decision. | Test missing controls, wrong version, unknown controls, duplicates, unapproved exemptions and all controls excluded. |
| Evidence metadata causes injection, uncontrolled egress or storage abuse. | Bound input fields and lists, validate typed data, render evidence as text, and avoid source dereferencing. | Reject oversized or malformed metadata. Verify source metadata renders as text without external requests. |
| A GRC change weakens target ownership verification or passive scanner operation. | Preserve the scanner's independent authorization, transport, scope and passive defaults. | Run the scanner regression suite with simulated targets. |
| Synthetic data or internal metrics are mistaken for attestation. | Mark demo catalogs and assessment results as synthetic. Maintain source and edition provenance. | Inspect synthetic catalog responses and the readiness view during the browser flow. |

## Pilot decisions

Confirm evidence retention and residency, production business role delegation, catalog publication governance, backup and restore objectives, and audit archival before operational use. The platform's [existing scanner threat model](../threat-model.md) continues to govern scanner activity. The [product requirements](../product/prd.md) track the unresolved pilot decisions.

## Beta document and inference threat model

| Threat | Required control | Verification |
| --- | --- | --- |
| An uploaded file renders active content or exhausts memory, CPU or storage. | Stream within configurable byte quotas, check detected content against the allowlist, and quarantine until scan and extraction succeed. Bound archive entries, expansion, parser time and text output. Distribute attachment downloads and inert preview through authorized routes. | Synthetic valid and malformed examples, resource-limit tests, unsupported content, scanner unavailable and rejected behavior. |
| Object state diverges from database state after interruption or retry. | Use private storage, revision-bound object identities, digest verification and explicit processing states. Publish preview only after verified processing. Reconcile incomplete work and record sensitive operations. | Inject object write, DB commit and worker failures. Verify cleanup or retry and independent denial of unready artifacts. |
| Retrieval returns another tenant's evidence or a citation that no longer applies. | Scope each query and citation lookup to the tenant, assessment, exact version and permitted current artifact revisions. Apply those filters to text and vector indexes. Preserve source hashes and location. | Identical-content cross-tenant fixtures, wrong revision and framework references, citation forgery and evidence supersession. |
| Document text attempts to redefine model instructions, tools or access. | Treat source text as untrusted context. Bound and authorize tools in deterministic code, validate output schema and citation identities, and keep proposal jobs separate from approvals and infrastructure mutation. | Synthetic adversarial document text, invalid tool requests, unauthorized controls, and model output with forged citation identities. |
| Inference leaks private evidence through external fallback, endpoints, telemetry or credentials. | Enforce private-only policy for every request and retry, limit outbound destinations, resolve secrets on the server, and restrict logs to approved metadata. Apply classification policy before provider access. | Deny cloud adapter and fallback under private-only mode. Exercise unapproved endpoint, missing or unauthorized secret reference and log redaction. |
| Concurrent jobs evade tenant budget or exaggerate the reported usage. | Enforce dispatch limits with authoritative policy and transactions. Record reservations and settle against measured usage where available. Distinguish estimates and reconcile cancellation and timeout behavior. | Concurrent near-budget jobs, timed-out usage, retries, cancellation and unavailable price telemetry. |
| An AI proposal or candidate finding association is treated as an approved result. | Expose pending and synthetic states, retain source and model provenance, and compute readiness only from eligible persisted evidence and independent review. | Agent/tool authorization tests and browser checks for both proposal and approved states, including stale evidence. |
| Unapproved or unlicensed regulatory material is published. | Require verified content, source hashes and human publication review before catalog release. Use synthetic fixtures while NCA ECC-2:2024 applicability, rights and qualified review are pending. | Verify claims of publisher, version and review in publication tests. Record source and approval evidence separately. |

Private object storage configuration, retention and deletion, allowed provider destinations, production data classification and regulatory source rights remain rollout decisions. The [PRD](../product/prd.md) tracks the approvals and required verification.
