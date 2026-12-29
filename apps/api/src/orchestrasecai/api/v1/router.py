from fastapi import APIRouter

from orchestrasecai.api.domains import mount_domains
from orchestrasecai.api.v1 import auth, health, orgs, projects
from orchestrasecai.api.v1.manifest import DOMAINS

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.add_api_route("/me", auth.me, methods=["GET"], tags=["auth"])
api_router.include_router(orgs.router)
api_router.include_router(projects.router)
mount_domains(api_router, DOMAINS)
