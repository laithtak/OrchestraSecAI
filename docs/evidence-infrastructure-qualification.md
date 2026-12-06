# Synthetic evidence infrastructure qualification

The artifact browser check uses the existing GRC API and ARQ worker with PostgreSQL,
Redis, an isolated S3-compatible LocalStack bucket, and a ClamAV Unix socket. It
never requires customer evidence or a paid service. CI starts the same storage and
scanner services with `apps/api/scripts/prepare_artifact_e2e.sh` and runs
`apps/api/scripts/verify_artifact_services.py` before the browser check.

From `apps/api`, with the API development dependencies, PostgreSQL, and Redis ready:

```bash
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test
export GRC_ARTIFACT_BUCKET=osc-synthetic-evidence
export GRC_ARTIFACT_S3_ENDPOINT=http://127.0.0.1:59003
export GRC_ARTIFACT_CLAMD_SOCKET=/tmp/osc-artifact-clam/clamd.sock
bash scripts/prepare_artifact_e2e.sh
python scripts/verify_artifact_services.py
alembic upgrade head
```

Start `uvicorn orchestrasecai.main:app` and
`arq orchestrasecai.workers.settings.WorkerSettings` with those variables and the
normal local database, Redis, and mock AI settings. The worker's artifact cron
claims quarantined uploads once per minute. Run `npm run test:e2e:artifacts` from
`apps/web` with the synthetic GRC author and other-tenant credentials documented
in `apps/web/e2e/grc-artifacts.spec.ts`. Set `GRC_E2E_API_URL` and, if another web
server already uses port 53100, `GRC_E2E_WEB_PORT`.

The service check verifies private bucket policy, write-once object behavior,
read/delete consistency, ClamAV clean and EICAR responses, and fail-closed
scanner loss followed by recovery. The browser check verifies quarantined-to-ready
processing, upload/download integrity, literal markup preview, and cross-tenant
denial. The PostgreSQL artifact integration tests cover revision invalidation,
orphan reconciliation, retention purge, and deletion audit. Parser limits are
covered by the parser unit tests and the extraction subprocess budget.

This fixture is an engineering qualification, not approval of pilot storage.
LocalStack data is disposable and its private bucket policy is a test of API
configuration, not production encryption, residency, backup, or restore. A pilot
requires selecting Saudi/GCC SaaS and customer-managed bucket locations,
documenting provider encryption and private access policies, proving backup and
restore on those deployments, and recording monthly storage, transfer, scanner,
backup, and monitoring costs against the USD 500 infrastructure budget. The
ClamAV container uses its bundled signature database for deterministic CI. A
pilot also needs signature-update monitoring and scanner resource limits.
