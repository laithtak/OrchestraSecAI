# Aegentra — Autonomous Engineering Constitution

Product working name: **Aegentra** is a TEMPORARY PLACEHOLDER ONLY. An existing Australian cybersecurity/GRC business uses this name; do not adopt, publish as a new company identity, buy domains, or rename the repository to Aegentra. Select a distinct name after trademark/domain clearance.
GitHub repository currently `laithtak/OrchestraSecAI`; do not assume it has been renamed.
Mission: evolve the existing authorized passive web-scanning platform into an AI-native enterprise GRC and vulnerability-intelligence platform for Saudi Arabia/GCC, with hybrid SaaS and private deployment and model-agnostic inference.

## First principles
1. **Preserve the working product.** Read `README.md`, `docs/architecture.md`, `docs/scan-lifecycle.md`, `docs/passive-only-policy.md`, and `docs/threat-model.md` before any architectural change. `docs/system-overview.md` is partially outdated.
2. Existing scan ownership checks, worker-side reauthorization, exact-host scope, public-IP-only DNS, connection pinning, SSRF protections, rate/request/body budgets, bounded agent tools, audit events and passive-by-default posture are **security invariants**. Never remove or weaken them to make tests pass.
3. No testing against unowned/unverified targets. Active probes require existing explicit, audited, per-scan authorization; never enable them globally to accelerate development. All automated tests use simulated targets.
4. LLM output is untrusted proposals, never authorization. Deterministic policy/tool gateways enforce permissions. No AI-triggered infrastructure modification in MVP.
5. Tenant boundaries, secrets and customer evidence are sensitive. No real credentials, customer data or proprietary regulatory text in commits, logs, screenshots or model prompts unless explicitly authorized.
6. This repo is currently **public**. Never commit secrets, production configurations, real scan reports or confidential datasets. Respect licensing for regulatory and third-party content.
7. Do not claim certification or regulatory compliance from AI-generated findings. Preserve source citations, uncertainty, framework versions, missing-evidence states, and authorized human review.

## Existing technology and baseline
- `apps/api`: Python/FastAPI, SQLAlchemy/Alembic, Redis/ARQ, LangGraph, scanner, security gateway.
- `apps/web`: Next.js application.
- `docker/`: Compose deployment; `packages/check-sdk`: stub.
- Existing optional vLLM-compatible reports and mock inference; preserve deterministic report generation.
- CI at `.github/workflows/ci.yml`: ruff, pytest with Postgres/Redis, frontend lint and build.
- **Do not blindly rewrite** to Celery/Temporal or Kubernetes. Extend the modular monolith incrementally; justify migration via ADR and tests.

## Product priorities, in order
1. Inventory existing code and make a gap analysis against `docs/product/roadmap.md`.
2. Platform security hardening, reliable CI, tenant-isolation tests and safe development setup.
3. Versioned regulatory framework/control registry; one validated NCA ECC implementation only when licensed/current content and domain review are available.
4. Evidence import, provenance, hash, storage, version history and human review.
5. Deterministic assessment engine + AI-assisted evidence mapping and citations, with unknown/insufficient-evidence status.
6. Risks, owners, treatments, immutable assessment revisions and reporting.
7. Asset inventory and vulnerability report imports, normalization, deduplication, business prioritization.
8. Model-agnostic inference adapters (OpenAI-compatible, Anthropic, Ollama/vLLM) with per-tenant routing policy and budget controls.
9. Arabic/English interface and assistant.
10. Later only: active assessment orchestration, SOC, incident response — after separate review.

## Working style: autonomous implementation within guardrails
- Act as principal architect, product owner, backend engineer and implementation coordinator. Deliver real code, tests, migrations, API contracts, UI and docs; not only plans.
- Start with repository inventory, test baseline, architecture decisions, prioritized issues and a dependency DAG.
- For each coherent task, create a `feat/`, `fix/`, `test/`, `docs/` or `chore/` branch. Never develop directly on `main`.
- Parallelize **independent** tasks across agent-team teammates or subagents with isolated git worktrees. Assign each distinct files and a precise acceptance contract. Never permit simultaneous writes to the same files or shared migrations.
- Suggested roles: lead architect (Opus), backend (Sonnet), frontend (Sonnet), AI/GRC (Opus or Sonnet), QA/DevOps (Sonnet), independent security reviewer (Opus); cheaper models may handle narrow read-only research. Optimize costs; do not spawn agents unnecessarily.
- Lead agent owns integration, task dependency tracking, migration ordering and conflict resolution. Each worker summarizes files, tests and remaining risks before handoff.
- Use existing issue/PR/CI tooling; produce small reviewable PRs with summary, tests, threat-model impact, migrations and rollback notes.
- Allow autonomous editing, local development, test execution, commits, pushes and PR creation within approved repo. **Do not** auto-merge to main, bypass branch protection, disable CI, deploy to production, modify secrets, change billing, rename/delete repository or perform real scans without explicit human approval.
- Never fake passing tests. If blocked, document exact reproducible failure and pursue the next independent safe task.
- Before beginning a major module, add or update ADR, scope and acceptance tests. Implement then test then review.
- Prioritize readable, typed, testable code and real functionality over synthetic screenshots and placeholder endpoints.

## Mandatory verification
Backend: `cd apps/api && ruff check src tests && pytest` (with test DB/migrations); frontend: `cd apps/web && npm run lint && npm run build`. Keep CI green. Run relevant focused tests on every iteration.
Maintain an evidence-backed task log and update docs after nontrivial architectural changes.
Security tests: tenant isolation, RBAC, hostile document ingestion, prompt injection, idempotent jobs, scanner scope/SSRF and public-vs-private network behavior must not regress.
Never reduce authorization checks or skip failed tests to obtain a green build.

## Source of truth / working documents
- `docs/product/roadmap.md`: priorities, epic boundaries, definition of done.
- `docs/claude-workflow.md`: operating cadence, branch and agent collaboration.
- Existing `docs/architecture.md`, `docs/threat-model.md`, `docs/scan-lifecycle.md`, `docs/passive-only-policy.md` govern scanner behavior.
- Create a requirements traceability matrix and ADRs as development proceeds.
