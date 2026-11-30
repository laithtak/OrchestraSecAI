# GRC Alpha data model

This logical model describes the records and integrity requirements for the Alpha. The SQLAlchemy mappings under `persistence/tables/grc.py` and Alembic revision `004_grc_alpha` define the physical schema.

```mermaid
erDiagram
    FRAMEWORK ||--o{ FRAMEWORK_VERSION : publishes
    FRAMEWORK_VERSION ||--|{ CONTROL : contains
    ORGANIZATION ||--o{ ASSESSMENT : owns
    FRAMEWORK_VERSION ||--o{ ASSESSMENT : pins
    ASSESSMENT ||--o{ CONCLUSION : records
    CONTROL ||--o{ CONCLUSION : assesses
    ASSESSMENT ||--o{ EVIDENCE : owns
    EVIDENCE ||--|{ EVIDENCE_REVISION : versions
    CONCLUSION ||--o{ EVIDENCE_MAPPING : cites
    EVIDENCE_REVISION ||--o{ EVIDENCE_MAPPING : supports
    CONCLUSION ||--o{ REVIEW : receives
    ASSESSMENT ||--o{ REMEDIATION : tracks
    CONTROL ||--o{ REMEDIATION : scopes
```

| Record | Identity and relationships |
| --- | --- |
| Framework | Stable identifier, display name and synthetic designation. |
| Framework version | Unique edition per framework with a stable version identity and source provenance. Publish with the complete control inventory. Preserve published versions and their controls. |
| Framework control | Identifier unique in the version. Different versions can carry the same control identifier. |
| Assessment run | Organization-owned identity pinned to one framework version for its lifetime. |
| Control conclusion | Append-only submission for a control in the run's exact version. Preserve actor, status and rationale. The latest submission determines live readiness for that run and control, including when its review is pending or rejected. |
| Applicability | Represent a proposed exclusion through a reasoned `not_applicable` conclusion. It becomes effective only after authorized approval. |
| Evidence | Stable organization- and assessment-owned identity. Each registration or supersession creates a revision. |
| Evidence revision | Append-only record with server registration and expiry times and bounded provenance metadata. Older revisions remain available to historical mappings and reviews. |
| Evidence mapping | Unique association from a conclusion to an exact evidence revision in the same assessment. |
| Assessment review | Append-only human decision linked to the exact conclusion and reviewer. Preserve actor and decision time. |
| Remediation | Organization- and assessment-owned item linked to the relevant control. Track an open or done state and preserve control identity. |

## Integrity and transaction rules

- Use composite foreign keys for organization, assessment, version and control where a reference crosses record types. A reference must belong to the same organization and run, and the referenced control must belong to the pinned version.
- Use database uniqueness for framework versions, versioned controls, evidence and conclusion revisions, and evidence mappings. Reject duplicate client references before creating append-only rows.
- Keep multi-row registration, submission, mapping and review writes atomic. Lock the assessment for relevant mutations, load current records under the lock, and reject stale requests that target a superseded conclusion or outdated evidence.
- Load conclusions and reviews through the assessment's organization and version. Use all version-specific control identifiers when calculating readiness, including controls with no conclusion row.
- Compute approval and expiry from authenticated reviewer records, persisted evidence timestamps and server time. A request may propose a conclusion or decision within the actor's permission.
- Treat evidence file retention, tamper-evident archival and formal historical reporting as separate product decisions. The Alpha stores evidence metadata in PostgreSQL.

## Migration verification

Exercise `alembic upgrade head` from a fresh database and from the scanner lifecycle baseline where feasible. Run tenant and version relationship tests against migrated PostgreSQL. The independent import branch and the GRC migration share the existing `003` parent during development. Resolve both Alembic heads deliberately when the branches are integrated and verify the unified lineage before deployment.

## Beta record relationships

The following logical additions extend the existing assessment and evidence identities. Concrete table and field definitions belong to the owning migrations.

| Record | Required lineage and scope |
| --- | --- |
| Artifact | Tenant, assessment and exact evidence revision, immutable digest and byte count, server-validated media type, classification, storage identity and provenance. Processing state controls availability. |
| Extraction and chunk | Exact source artifact, evidence revision, source location, model or extractor version where applicable, text and indexing state. Tenant and revision keys remain in retrieval filters and citation references. |
| Regulatory source and draft publication | Source integrity hash and publisher metadata, applicable jurisdiction and framework edition, version-specific control references, review and publication state. Published inventories continue to be immutable. |
| Model configuration and usage | Organization and use case govern model choice, policy, provider reference and limits. Store credential references separately from request and response data. Usage ties to organization, provider, model, time, job and measured or estimated quantities. |
| Proposal job and proposal | Organization, run, exact version and control, job lifecycle, model and prompt versions, uncertainty, proposed status and cited evidence or regulatory sources. Review actions remain attached to decisions in the existing control review flow. |
| Finding association | Organization, finding identity, assessment and candidate control identity. A candidate association is advisory and distinct from a persisted review decision. |
