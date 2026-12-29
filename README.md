<p align="center">
  <img src="docs/Gemini_Generated_Image_pa9wjvpa9wjvpa9w.png" alt="OrchestraSecAI — passive web security scanner" width="100%" />
</p>

# OrchestraSecAI

AI-assisted GRC and vulnerability-intelligence platform built on an authorized, passive-by-default
web security scanner. It is a modular monolith with a FastAPI API, ARQ workers, PostgreSQL (with
pgvector), Redis and a Next.js UI. GRC inference uses a tenant-scoped gateway. Report enrichment uses a separate inference client.
Deterministic reports and a mock AI mode keep it usable with no model at all.

> **Release status** · Synthetic review environment. The evidence workflow has passed
> [CI with disposable infrastructure](https://github.com/laithtak/OrchestraSecAI/actions/runs/52579329447).
> See [release gates](docs/engineering-checkpoint.md) before using customer data.

## What it does

| Area | Capabilities |
|------|--------------|
| **Passive scanning** | DNS TXT ownership verification, exact-host scope, SSRF-safe egress, durable scan lifecycle, header/cookie/TLS/disclosure checks, deterministic reports with optional AI enrichment |
| **GRC assessments** | Versioned frameworks and controls, assessments, evidence revisions with expiry, separate author and reviewer, readiness and remediation |
| **Risk register** | Organization-scoped risk records, version history, residual and inherent scores, treatment and expiring owner acceptance through the API |
| **Regulatory catalog** | Tenant-scoped catalog drafts, comparison with published versions, immutable publication |
| **Evidence artifacts** | Upload to private S3-compatible storage with SHA-256 hashing, ClamAV malware scanning before acceptance, resource-limited extraction (PDF, DOCX, TXT, CSV), optional local OCR, retention and purge, orphan reconciliation |
| **Retrieval** | Tenant- and revision-scoped PostgreSQL full-text search, optional pgvector hybrid ranking, page/section provenance for citations, English/Arabic language hints |
| **AI proposals** | Advisory control-assessment proposals that must cite evidence chunks; output is treated as untrusted and never changes status without human review |
| **Model gateway** | Per-tenant routing policy and budgets across `mock`, `openai_compatible`, `vllm`, `ollama` and `anthropic` providers; usage accounting; private-host and metadata-endpoint SSRF protection |
| **Vulnerability intelligence** | CSV/JSON report import with idempotent receipts, normalization and deduplication, advisory snapshots, asset criticality, remediation tracking, candidate GRC gap linking |
| **Web UI** | Dashboard, targets, scans, vulnerabilities and a bilingual (English/Arabic) GRC workspace with evidence, proposals and owner AI settings |

AI output is a proposal, not an authorization or a compliance determination. The platform does
not certify regulatory compliance. Shipped catalog content is synthetic.

## Quick start (Docker)

The Compose quick start is a development environment. It intentionally uses development seed data,
mock AI, and local service credentials; it is not a production deployment configuration.

```bash
cd OrchestraSecAI
cp .env.example .env
docker compose -f docker/compose/docker-compose.yml up --build
```

- **Web UI:** http://localhost:3000  
- **API:** http://localhost:8000/api/v1/health  
- **OpenAPI:** http://localhost:8000/api/v1/openapi.json  

Compose uses `pgvector/pgvector:pg16` (the same image as CI) because migration
`008_grc_artifact_vectors` requires the `vector` extension. If you have an existing
`postgres_data` volume created with the earlier `postgres:16-alpine` image, recreate it
(`docker compose ... down -v`) or run `REINDEX DATABASE orchestrasecai;` after switching. The
two images use different C libraries, so text index collation can differ.

Default seed user (from `.env`):

- Email: `admin@orchestrasec.local`
- Password: `changeme123`

## Local development

### API + worker

Requires Python 3.12+, PostgreSQL 16 with the `vector` extension available, and Redis 7.

```bash
cd apps/api
pip install -e ".[dev]"
export DATABASE_URL=postgresql+asyncpg://orchestrasec:orchestrasec@localhost:5432/orchestrasecai
export DATABASE_URL_SYNC=postgresql://orchestrasec:orchestrasec@localhost:5432/orchestrasecai
export REDIS_URL=redis://localhost:6379/0
alembic upgrade head
uvicorn orchestrasecai.main:app --reload --port 8000
# separate terminal (also runs the stale-scan reaper every minute):
arq orchestrasecai.workers.settings.WorkerSettings
```

### Verifying a domain you own

1. **Targets → Add** `https://app.your-domain.com` (must resolve to a public address).
2. **Generate token** and copy the value (it is shown once).
3. Publish a DNS TXT record `_orchestrasec.app.your-domain.com` with that value.
4. **Check DNS**. Once verified, the target can be scanned for
   `DOMAIN_VERIFICATION_MAX_AGE_DAYS` (default 30) before it must be re-checked.

### Local demo (mock target, no external traffic)

Runs the full lifecycle — registration, DNS verification, authorized scan, findings,
deterministic report, cancellation — through the real API and worker code against
PostgreSQL, using an in-process DNS and a mock web server:

```bash
cd apps/api
alembic upgrade head
python scripts/demo_lifecycle.py   # writes reports to apps/api/demo-output/
```

The data is created in the seeded development organization, so it is visible in the web
UI afterwards.

### Web

```bash
cd apps/web
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

### Dev Compose (hot reload)

```bash
docker compose -f docker/compose/docker-compose.dev.yml up
```

### GPU vLLM profile (optional)

```bash
docker compose -f docker/compose/docker-compose.yml -f docker/compose/docker-compose.gpu.yml --profile gpu up
```

Set `MOCK_AI=false` and `VLLM_BASE_URL` to your inference endpoint.

## GRC workspace

The GRC workspace (`/grc` in the web UI, `/api/v1/grc/...` in the API) uses PostgreSQL for
synthetic framework assessments, evidence revisions, independent review, readiness and
remediation. Run the local workflow with separate author and reviewer accounts using the
[synthetic demo instructions](docs/architecture/grc-system-design.md#run-the-synthetic-demo-locally).

### Evidence artifacts

File uploads are stored in a private S3-compatible bucket. They are accepted only after a
ClamAV scan and are extracted in a resource-limited subprocess. Uploads stay disabled until
storage and scanning are configured:

| Variable | Default | Purpose |
|----------|---------|---------|
| `GRC_ARTIFACT_BUCKET` | _(empty)_ | Private bucket for evidence files |
| `GRC_ARTIFACT_S3_ENDPOINT` / `GRC_ARTIFACT_S3_REGION` | _(empty)_ / `us-east-1` | S3-compatible endpoint |
| `GRC_ARTIFACT_CLAMD_SOCKET` | _(empty)_ | ClamAV daemon socket used before acceptance |
| `GRC_ARTIFACT_MAX_BYTES` | 50 MiB | Upload size limit (max 100 MiB) |
| `GRC_ARTIFACT_RETENTION_DAYS` | `365` | Content and extracted-text retention window |
| `GRC_EVIDENCE_VALIDITY_DAYS` | `90` | Default evidence revision validity |
| `GRC_ARTIFACT_OCR_ENABLED` | `false` | Opt-in local OCR for scanned PDFs (`pdftoppm` + `tesseract`) |
| `GRC_ARTIFACT_OCR_LANGUAGE` | `eng` | `eng`, `ara` or `eng+ara` |

See [artifact retention](docs/grc-artifact-retention.md), [evidence OCR](docs/grc-evidence-ocr.md)
and [hybrid retrieval](docs/architecture/grc-hybrid-retrieval.md).

### AI settings and proposals

Organization owners configure providers, routing and budgets under `/api/v1/grc/ai`. Proposals
are generated per control (`POST /api/v1/grc/assessments/{id}/controls/{control_id}/proposals`).
Each proposal keeps its citations, model and uncertainty, and remains advisory until a human
reviews it. With `MOCK_AI=true`, a deterministic mock provider is used.

## Vulnerability intelligence

Import existing scanner or pentest reports as CSV or JSON under `/api/v1/vulnerability-imports`.
Triage them under `/api/v1/vulnerability-triage` (asset inventory, business criticality,
remediation, candidate GRC gaps), or use the `/vulnerabilities` page. Imports never trigger
scans or change scan authorization. See [vulnerability imports](docs/vulnerability-imports.md).

## Application environments

`APP_ENV` accepts `development`, `test`, or `production` and defaults to `development`.
Production mode refuses to start unless all of the following are true:

- `JWT_SECRET` is not a published placeholder and is at least 32 bytes.
- `DATABASE_URL` and `DATABASE_URL_SYNC` do not use the published development credentials.
- `SEED_ENABLED=false` prevents automatic creation of the development owner account.
- `MOCK_AI=false` uses a real OpenAI-compatible inference endpoint.
- `CORS_ORIGINS` is empty or contains explicit HTTPS origins with no path, credentials or wildcard.
- `ACTIVE_PROBES_ALLOWED=false` keeps production passive.
- Token lifetimes, worker concurrency, rate limits and request budgets are positive.
- `TRUSTED_PROXY_DEPTH` is nonnegative. Match the actual trusted proxy chain.
- `RATE_LIMIT_FAIL_OPEN=false` preserves rate limits when Redis is unavailable.

Production validation is shared by the API, worker, and other processes that load application
settings. Invalid configuration stops the process before it serves requests or executes jobs.

## Architecture

| Layer | Path | Role |
|-------|------|------|
| API | `apps/api/src/orchestrasecai/api/v1/` | REST: auth, orgs, targets, scans, findings, reports, GRC, catalog, artifacts, proposals, AI settings, vulnerability imports and triage |
| Domain | `apps/api/src/orchestrasecai/domain/` | Business rules for scans, GRC and vulnerability intelligence |
| Persistence | `apps/api/src/orchestrasecai/persistence/`, `apps/api/alembic/` | SQLAlchemy models and linear Alembic migrations (`001`–`012`) |
| Scanner | `apps/api/src/orchestrasecai/scanner/` | Crawler and plugin runtime behind the egress gateway |
| Checks (plugins) | `apps/api/src/orchestrasecai/checks/` | Header, cookie, TLS, disclosure |
| Security | `apps/api/src/orchestrasecai/security/` | Egress and SSRF policy, scope, auth, RBAC, redaction |
| Workers | `apps/api/src/orchestrasecai/workers/` | ARQ scan, AI analysis, artifact processing and retention jobs, stale-scan reaper |
| AI | `apps/api/src/orchestrasecai/ai/` | Report client, YAML prompts, `grc_gateway` (policy, budgets, providers) |
| Agent | `apps/api/src/orchestrasecai/agent/` | LangGraph agent with bounded tools |
| Web | `apps/web/` | Next.js dashboard and GRC workspace |
| Deployment | `docker/compose/` | Default, dev (hot reload) and GPU Compose files |

## Feature flags

| Variable | Default | Purpose |
|----------|---------|---------|
| `MOCK_AI` | `true` | Canned AI JSON and mock GRC provider, no GPU or API key |
| `ADVISORY_REFRESH_ENABLED` | `false` | Daily CISA KEV and FIRST EPSS advisory refresh in the worker |
| `QDRANT_ENABLED` | `false` | Similar-finding embeddings |
| `MULTI_TENANT_ENABLED` | `false` | Org switcher (UI stub) |

## Security

- **Verified targets only:** DNS TXT ownership challenge (random, hashed, expiring tokens)
  enforced by the API and again by the worker — see `docs/scan-lifecycle.md`
- **Network egress policy:** exact-host scope, every redirect hop validated, public-only
  DNS with connection pinning, request/response budgets — see `docs/threat-model.md`
- **Passive by default:** active probes need `ACTIVE_PROBES_ALLOWED=true` plus an audited
  per-scan opt-in by an owner/admin — see `docs/passive-only-policy.md`
- **Durable lifecycle:** `queued → running → completed | failed | cancelled | timed_out`,
  atomic transitions, leases, cancellation, crash recovery
- **Deterministic reports:** generated without an LLM; AI enrichment is optional and
  labelled non-authoritative
- **Tenant isolation:** every GRC, artifact, retrieval, proposal and vulnerability query is
  scoped to the caller's organization. Cross-tenant lookups return 404 and are covered by tests.
- **Untrusted AI and documents:** uploaded files are malware-scanned and parsed in a
  resource-limited sandbox. Model output must cite evidence and is validated before storage.
  Inference endpoints are checked against private and metadata addresses. See
  [`docs/architecture/grc-threat-model.md`](docs/architecture/grc-threat-model.md).

## Tests

```bash
(cd apps/api && ruff check . && ruff format --check . && alembic upgrade head && pytest -q)
(cd apps/web && npm ci && npm run lint && npm run typecheck && npm run build)
```

`tests/integration` runs against PostgreSQL (after `alembic upgrade head`) using the
`DATABASE_URL` from the environment and is skipped when no migrated database is
reachable. DNS and HTTP are always simulated in-process; no test contacts a real target.
To run them locally with throwaway containers:

```bash
docker run -d --name osc-pg -e POSTGRES_USER=orchestrasec -e POSTGRES_PASSWORD=orchestrasec -e POSTGRES_DB=orchestrasecai -p 55432:5432 pgvector/pgvector:pg16
docker run -d --name osc-redis -p 56379:6379 redis:7-alpine
export DATABASE_URL=postgresql+asyncpg://orchestrasec:orchestrasec@localhost:55432/orchestrasecai DATABASE_URL_SYNC=postgresql://orchestrasec:orchestrasec@localhost:55432/orchestrasecai REDIS_URL=redis://localhost:56379/0 APP_ENV=test
cd apps/api && alembic upgrade head && pytest
```

## Documentation

| Topic | Document |
|-------|----------|
| Roadmap, PRD, traceability | [`docs/product/`](docs/product/) |
| Platform architecture | [`docs/architecture.md`](docs/architecture.md) |
| GRC design, data model, threat model | [`docs/architecture/`](docs/architecture/) |
| Scan lifecycle and passive-only policy | [`docs/scan-lifecycle.md`](docs/scan-lifecycle.md), [`docs/passive-only-policy.md`](docs/passive-only-policy.md) |
| Platform threat model | [`docs/threat-model.md`](docs/threat-model.md) |
| Current status and open gates | [`docs/engineering-checkpoint.md`](docs/engineering-checkpoint.md), [`docs/engineering-register.md`](docs/engineering-register.md) |
| Contributor and agent workflow | [`docs/claude-workflow.md`](docs/claude-workflow.md), [`CLAUDE.md`](CLAUDE.md) |

`docs/system-overview.md` is partially outdated.

## License

Proprietary — OrchestraSecAI MVP.
