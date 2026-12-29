from fastapi import APIRouter

from orchestrasecai.api.v1 import (
    auth,
    findings,
    grc,
    grc_ai_settings,
    grc_artifacts,
    grc_catalog,
    grc_proposals,
    grc_risks,
    health,
    orgs,
    policies,
    projects,
    reports,
    scans,
    targets,
    vulnerability_imports,
    vulnerability_triage,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)

from orchestrasecai.api.v1.auth import me as me_endpoint

api_router.add_api_route("/me", me_endpoint, methods=["GET"], tags=["auth"])
api_router.include_router(orgs.router)
api_router.include_router(projects.router)
api_router.include_router(targets.router)
api_router.include_router(policies.router)
api_router.include_router(scans.router)
api_router.include_router(findings.router)
api_router.include_router(reports.router)
api_router.include_router(grc.router)
api_router.include_router(grc_catalog.router)
api_router.include_router(vulnerability_imports.router)
api_router.include_router(grc_artifacts.router)
api_router.include_router(grc_ai_settings.router)
api_router.include_router(grc_proposals.router)
api_router.include_router(grc_risks.router)
api_router.include_router(vulnerability_triage.router)
