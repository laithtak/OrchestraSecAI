# Aegentra product delivery roadmap (working scope)

Status: draft engineering backlog, not a claim that features are already complete.
Target: Saudi/GCC B2B GRC and vulnerability intelligence, hybrid deployment, solo-founder delivery, operating infrastructure budget < $500/month excluding labor and expert review.

## Existing foundation (verify in code)
FastAPI/Next.js modular monolith, PostgreSQL, Redis/ARQ, LangGraph scanning planner, target DNS authorization, passive scanner, deterministic checks, reports, optional vLLM enrichment, Docker Compose, CI. Retain this foundation.

## P0 — first credible GRC pilot
- Framework registry with versioned controls, control applicability, source provenance and legal/content permissions.
- Organization assets, identity and tenant authorization hardening.
- Evidence upload/import: safe parsing, storage, hashes, source metadata, versioning, reviewer actions.
- Deterministic assessment lifecycle with states: compliant, partial, noncompliant, insufficient evidence, not assessed, not applicable.
- AI-assisted but non-authoritative evidence/control mapping, citations, uncertainty, per-tenant model routing.
- GRC risk register with owner, approval and treatment tracking.
- CSV/JSON vulnerability report import, normalized findings and deduplication, link to assets and controls.
- Executive overview and evidence-based export.
- API, migration, integration and negative/security tests for each slice.

## P1 — post-pilot
Read-only cloud evidence connectors; cross-framework mappings; Arabic-first review UI; remediation ticket integrations; assessment scheduling; additional inference adapters and benchmarks.

## Out of MVP
Autonomous pentesting/exploitation, SIEM replacement, always-on SOC, endpoint isolation, credential revocation, automated infrastructure changes, formal compliance certification, production deployment without independent security review.

## Required artifacts
`docs/product/prd.md` with verifiable requirements and acceptance criteria; current/as-built architecture ADRs; schema ERD; API contracts; threat model; model evaluation harness; deployment runbook; security test plan.

## Definition of done
Implemented, typed and documented; user-facing feature exercised; negative RBAC and tenant tests; migrations covered; CI passing; evidence/AI output provenance preserved; safe rollback; security review for high-impact code.

## First execution wave (independent)
1. **Audit:** establish test baseline; catalog existing APIs and schema; produce gap matrix; repair failing CI without relaxing checks.
2. **Specification:** convert approved PRD into `docs/product/prd.md` with IDs, traceability and critical unresolved decisions.
3. **Design:** propose versioned control/evidence schema and ADR, with migrations only once ownership and review are settled.
4. **UI discovery:** map current Next.js components and propose safe incremental GRC navigation, without altering scanner UX until contracts are agreed.

After these, implement smallest complete slice: approved framework demo fixtures (clearly synthetic), evidence upload, reviewable mapping, approved assessment and report. Regulatory control text must be sourced from materials the project is authorized to use.
