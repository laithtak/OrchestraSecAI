# GRC foundation: iteration 1

Scope: deterministic readiness calculation, independent of scanners and model providers.
This is a domain-layer primitive, not a complete GRC API or a regulatory certification.

## Contract
Callers must supply one assessment per control in the selected framework version,
including controls without evidence. Approval and evidence freshness must be derived
from trusted server-side records, never accepted as authoritative client input.
Unapproved assessments become not assessed. Stale evidence becomes insufficient.
Only approved non-applicability removes controls from the denominator.
Empty applicable sets yield no score, not 100%. Duplicate control IDs are rejected.

Readiness = (compliant + 0.5 * partial) / applicable * 100.
Coverage = validated compliant, partial and non-compliant controls / applicable * 100.
This is an internal metric, not an official NCA measure.

## Next implementation boundaries
- Versioned framework/control registry and synthetic test fixtures.
- Tenant-scoped assessment and immutable approval records.
- Evidence provenance, freshness, authorization and safe ingestion.
- API and UI exposing approved results, not client-supplied status flags.
- Independent GRC expert review and framework content licensing.

Existing scanner scope, target verification and egress policies remain unchanged.
No external network requests or LLM calls are introduced.
