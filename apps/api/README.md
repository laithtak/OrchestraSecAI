# OrchestraSecAI API

Python 3.12 FastAPI backend.

## GRC assessment CSV export

An actor with assessment read permission can download the current control inventory at
`GET /api/v1/grc/assessments/{assessment_id}/export.csv`. The export includes the pinned
framework version, synthetic marker, generation time, server-derived readiness and coverage,
each control's effective status, and current conclusion, evidence-revision and review IDs.
It applies the same organization boundary and readiness calculation as the assessment API.
Exports are generated on request and are not retained as immutable audit snapshots.

## Cited GRC proposal jobs

An authorized analyst can submit `POST /api/v1/grc/assessments/{assessment_id}/controls/{control_id}/proposal-jobs` with a bounded `query`. It returns a queued job ID. Poll `GET /api/v1/grc/assessments/{assessment_id}/proposal-jobs/{job_id}` for state, then read the resulting proposal at `/proposals/{job_id}` after success. An authorized writer can cancel a queued or running job with `POST /proposal-jobs/{job_id}/cancel`. The existing synchronous proposal route remains available.

The ARQ worker leases each job, retries at most twice, and requeues committed jobs through its cron if initial enqueue fails or a lease expires. Proposal inference checks the actor's current permission and revalidates tenant-owned, current citations before committing. Cancellation during inference prevents the leased result from being saved. The worker needs PostgreSQL, Redis and the configured model gateway. This increment provides durable cited proposals, while the broader multi-stage agent workflow and browser acceptance remain under issue #31.

## Synthetic GRC risk register

`/api/v1/grc/risks` provides an organization-scoped register for human-entered risks. Each record has an owner, optional asset and assessment links, likelihood and impact values from 1 to 5, server-derived inherent and residual scores, and a treatment plan. Analysts and administrators may create or revise records. Changes use `expected_version`; a revision invalidates any prior acceptance. Only an organization owner may call `POST /api/v1/grc/risks/{id}/acceptance` with a rationale and future expiry. Authorized audit readers may inspect append-only version snapshots at `GET /api/v1/grc/risks/{id}/history`. Risk acceptance does not alter GRC control approval or readiness. Thresholds, control associations and production delegation policy remain provisional.
