# GRC foundation

Scope: deterministic readiness calculation, independent of scanners and model providers.
This is a domain-layer primitive, not a complete GRC API or a regulatory certification.

## Contract
Use `FrameworkRegistry.readiness` with the exact framework ID and version. The registry
validates control IDs and associates each submitted assessment with its recorded
framework version. Controls missing from the submission count as unassessed.
Approval and evidence freshness originate from trusted server-side records. A future
API must derive them from persisted reviews and evidence metadata. The lower-level
`calculate_readiness` accepts an already complete inventory.
Unapproved assessments become not assessed. Stale evidence becomes insufficient.
Only approved non-applicability removes controls from the denominator.
Empty applicable sets yield no score, not 100%. Duplicate control IDs are rejected.

Readiness = (compliant + 0.5 * partial) / applicable * 100.
Coverage = validated compliant, partial and non-compliant controls / applicable * 100.
This is an internal metric, not an official NCA measure.

## Next implementation boundaries
- Tenant-scoped assessment and immutable approval records.
- Evidence provenance, freshness, authorization and safe ingestion.
- API and UI exposing approved results, not client-supplied status flags.
- Independent GRC expert review and framework content licensing.

Existing scanner scope, target verification and egress policies remain unchanged.
No external network requests or LLM calls are introduced.
