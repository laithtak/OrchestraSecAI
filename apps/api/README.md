# OrchestraSecAI API

Python 3.12 FastAPI backend.

## Synthetic GRC risk register

`/api/v1/grc/risks` provides an organization-scoped register for human-entered risks. Each record has an owner, optional asset and assessment links, likelihood and impact values from 1 to 5, server-derived inherent and residual scores, and a treatment plan. Analysts and administrators may create or revise records. Changes use `expected_version`; a revision invalidates any prior acceptance. Only an organization owner may call `POST /api/v1/grc/risks/{id}/acceptance` with a rationale and future expiry. Authorized audit readers may inspect append-only version snapshots at `GET /api/v1/grc/risks/{id}/history`. Risk acceptance does not alter GRC control approval or readiness. Thresholds, control associations and production delegation policy remain provisional.
