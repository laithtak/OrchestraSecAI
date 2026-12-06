# OrchestraSecAI API

Python 3.12 FastAPI backend.

## GRC assessment CSV export

An actor with assessment read permission can download the current control inventory at
`GET /api/v1/grc/assessments/{assessment_id}/export.csv`. The export includes the pinned
framework version, synthetic marker, generation time, server-derived readiness and coverage,
each control's effective status, and current conclusion, evidence-revision and review IDs.
It applies the same organization boundary and readiness calculation as the assessment API.
Exports are generated on request and are not retained as immutable audit snapshots.
