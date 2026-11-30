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
