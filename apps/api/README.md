# OrchestraSecAI API

Python 3.12 FastAPI backend.

## Cited GRC proposal jobs

An authorized analyst can submit `POST /api/v1/grc/assessments/{assessment_id}/controls/{control_id}/proposal-jobs` with a bounded `query`. It returns a queued job ID. Poll `GET /api/v1/grc/assessments/{assessment_id}/proposal-jobs/{job_id}` for state, then read the resulting proposal at `/proposals/{job_id}` after success. An authorized writer can cancel a queued or running job with `POST /proposal-jobs/{job_id}/cancel`. The existing synchronous proposal route remains available.

The ARQ worker leases each job, retries at most twice, and requeues committed jobs through its cron if initial enqueue fails or a lease expires. Proposal inference checks the actor's current permission and revalidates tenant-owned, current citations before committing. Cancellation during inference prevents the leased result from being saved. The worker needs PostgreSQL, Redis and the configured model gateway. This increment provides durable cited proposals, while the broader multi-stage agent workflow and browser acceptance remain under issue #31.
