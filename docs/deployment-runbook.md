# Deployment and recovery runbook

This is a review procedure for hosted SaaS and customer-managed pilots. The repository's Compose files are development examples. A deployment requires the qualifications in the [current requirements matrix](product/requirements-traceability.md#current-implementation-matrix-2026-12-05) and an independent security review.

## Release inputs

Record the exact Git commit, container image digests, migration head, configuration version and approved framework editions for every release. Build and test the same commit in an isolated environment. The CI workflow in `.github/workflows/ci.yml` runs Ruff, API tests, PostgreSQL migration rehearsals, web lint, type checking, build and one GRC browser flow. Run artifact, AI and vulnerability browser flows with dedicated fixtures before a pilot release.

## Hosted SaaS

Provision a private application network in an approved region. Place the API behind TLS ingress and keep PostgreSQL, Redis, the worker and object storage on private routes. Use PostgreSQL 16 with pgvector. Use a private S3-compatible bucket and ClamAV socket when artifact upload is enabled. Scope credentials per service and tenant-aware application policy. Provide a managed secret store, per-environment identities, encryption keys, backup retention, alerting and audit-log export. Measure monthly infrastructure spend against the USD 500 target. The target excludes founder labor and independent review.

Set `APP_ENV=production`, `SEED_ENABLED=false`, `MOCK_AI=false`, `ACTIVE_PROBES_ALLOWED=false`, `RATE_LIMIT_FAIL_OPEN=false`, a unique non-placeholder `JWT_SECRET` of at least 32 bytes, explicit HTTPS origins in `CORS_ORIGINS`, and protected PostgreSQL and Redis URLs. Set only the approved provider destinations and credentials. Preserve `private_only` routing for classified data. The `.env.example` and Compose defaults contain development credentials and local origins; replace them in a deployment-specific configuration. `NEXT_PUBLIC_API_URL` is compiled into the web build, so build it for the intended public API origin.

Apply Alembic migrations from the release commit in a single controlled job before API and worker rollout. Check `alembic heads` and compare its single head with the recorded release. Verify `GET /api/v1/health`, login, a synthetic assessment read, worker job completion and rate limiting before opening access. Maintain separate synthetic and real data paths.

## Customer-managed deployment

The customer selects region, private network, approved model endpoints, bucket, encryption keys, backup retention and identity integration. Deliver versioned image digests, migrations, environment variable reference, egress requirements and a synthetic acceptance pack. Run the same migration and smoke sequence inside the customer's boundary. Confirm whether telemetry, Sentry and OTLP exporters may send data outside that boundary. Record who operates PostgreSQL, Redis, ClamAV, object storage, secrets, logs and recovery. Do not enable real regulatory content until its source rights and independent review are documented.

## Backup and restore rehearsal

Quiesce write traffic or use a PostgreSQL-consistent snapshot. Capture the PostgreSQL database, private object bucket versions, encryption-key references and application configuration at a coordinated recovery point. Redis holds queue state, so record in-flight jobs and reconcile them after restore rather than treating a Redis snapshot as authoritative evidence. Restore into an isolated environment with no external provider access. Apply only the release's compatible migration state, verify artifact hashes and authorized downloads, replay orphan reconciliation, inspect retention deadlines, and confirm audit history and tenant boundaries. Record elapsed restore time and data loss to establish recovery time and recovery point objectives. The repository does not yet provide a tested production backup/restore procedure or approved objectives.

## Rollback and incident handling

Prefer rolling back application images to a schema-compatible version. Rehearse migrations and rollback in a clone before a production change. A database downgrade can discard or reinterpret data, so restore a coordinated database and bucket backup when compatibility is lost. Disable artifact ingestion if the scanner or storage fails. Keep rejected uploads quarantined and reconcile orphan objects through the existing worker. Preserve audit events, request IDs, image digests and configuration revisions for incident review. Rotate exposed credentials through the deployment secret store, revoke affected sessions, and verify tenant data boundaries before reopening traffic.

## Security qualification gaps

- MFA, OIDC/SSO and automated role provisioning are not implemented in the current auth path. Define enterprise identity policy and implement it before claiming enterprise readiness.
- Compose has published development API/web ports and fixed PostgreSQL credentials. A production network and secret configuration require review.
- Production backup/restore, audit integrity export, incident response, residency and recovery objectives need measured rehearsals.
- Per-tenant provider routing and budgets have synthetic tests. Live provider, private-only routing and cost qualification remain.
- Dependency and image scanning, TLS ingress, key rotation, observability alerts and penetration review must be part of the release gate.
