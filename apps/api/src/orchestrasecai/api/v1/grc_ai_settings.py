"""Organization-owner operations for the Beta GRC model gateway."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from orchestrasecai.ai.grc_gateway import (
    BudgetUnavailable,
    Gateway,
    GatewayPolicyError,
    TenantPolicy,
)
from orchestrasecai.ai.grc_gateway.budget import DailyUsage, RedisBudget
from orchestrasecai.ai.grc_gateway.policy import (
    DeploymentPolicy,
    ProviderKind,
    load_deployment_policy,
)
from orchestrasecai.ai.grc_gateway.tenant import (
    TENANT_AI_SETTINGS_KEY,
    load_tenant_policy,
    read_tenant_policy,
)
from orchestrasecai.api.deps import require_perm
from orchestrasecai.api.schemas import UserOut
from orchestrasecai.api.services.audit import log_audit
from orchestrasecai.persistence.session import get_db
from orchestrasecai.persistence.tables.core import Organization

router = APIRouter(prefix="/grc/ai", tags=["grc-ai"])
Owner = Annotated[UserOut, Depends(require_perm("org:write"))]
DB = Annotated[AsyncSession, Depends(get_db)]
MAX_SETTINGS_BYTES = 16_384


class ProviderChoice(BaseModel):
    id: str
    kind: ProviderKind
    model: str
    private: bool


class SettingsView(BaseModel):
    policy: TenantPolicy
    demo: bool
    daily_token_ceiling: int
    daily_cost_ceiling_microusd: int
    available_providers: list[ProviderChoice]


class HealthView(BaseModel):
    provider_id: str
    reachable: bool


def _deployment() -> DeploymentPolicy:
    try:
        return load_deployment_policy()
    except GatewayPolicyError:
        raise HTTPException(503, "Inference is unavailable") from None


def _budget(request: Request) -> RedisBudget:
    redis: Redis | None = getattr(request.app.state, "redis", None)
    if redis is None:
        raise HTTPException(503, "AI usage accounting is unavailable")
    return RedisBudget(redis)


async def _organization(db: AsyncSession, org_id: UUID, *, lock: bool = False) -> Organization:
    query = select(Organization).where(Organization.id == org_id)
    if lock:
        query = query.with_for_update()
    org = await db.scalar(query)
    if org is None:
        raise HTTPException(404, "Organization not found")
    return org


def _view(deployment: DeploymentPolicy, org_id: UUID, policy: TenantPolicy) -> SettingsView:
    return SettingsView(
        policy=policy,
        demo=deployment.demo,
        daily_token_ceiling=deployment.daily_token_ceiling,
        daily_cost_ceiling_microusd=deployment.daily_cost_ceiling_microusd,
        available_providers=[
            ProviderChoice(
                id=provider.id, kind=provider.kind, model=provider.model, private=provider.private
            )
            for provider in deployment.providers(org_id).values()
        ],
    )


async def _parse_policy(request: Request) -> TenantPolicy:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise HTTPException(415, "AI settings require application/json")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_SETTINGS_BYTES:
            raise HTTPException(413, "AI settings request is too large")
        body.extend(chunk)
    try:
        return TenantPolicy.model_validate_json(body)
    except ValidationError:
        # Generic response avoids reflecting an accidentally submitted credential.
        raise HTTPException(422, "Invalid AI settings") from None


@router.get("/settings")
async def get_settings(owner: Owner, db: DB) -> SettingsView:
    deployment = _deployment()
    org = await _organization(db, owner.org_id)
    try:
        policy = read_tenant_policy(org.settings)
    except GatewayPolicyError:
        raise HTTPException(409, "Saved AI settings require review") from None
    return _view(deployment, org.id, policy or deployment.default_policy())


@router.put(
    "/settings",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/TenantPolicy"}}
            },
        },
    },
)
async def put_settings(request: Request, owner: Owner, db: DB) -> SettingsView:
    policy = await _parse_policy(request)
    deployment = _deployment()
    try:
        deployment.validate_tenant_policy(owner.org_id, policy)
    except GatewayPolicyError as error:
        raise HTTPException(422, str(error)) from None

    org = await _organization(db, owner.org_id, lock=True)
    org.settings = {**(org.settings or {}), TENANT_AI_SETTINGS_KEY: policy.model_dump(mode="json")}
    await log_audit(
        db,
        org.id,
        owner.id,
        "grc_ai.settings.update",
        "grc_ai_settings",
        str(org.id),
        metadata={"private_only": policy.private_only, "use_case_count": len(policy.routes)},
    )
    await db.commit()
    return _view(deployment, org.id, policy)


@router.get("/usage")
async def get_usage(request: Request, owner: Owner) -> DailyUsage:
    try:
        return await _budget(request).usage(owner.org_id)
    except BudgetUnavailable:
        raise HTTPException(503, "AI usage accounting is unavailable") from None


@router.get("/providers/{provider_id}/health")
async def get_health(
    provider_id: Annotated[str, Path(pattern=r"^[a-z][a-z0-9_-]{0,47}$")],
    request: Request,
    owner: Owner,
) -> HealthView:
    gateway = Gateway(_deployment(), _budget(request), load_tenant_policy)
    try:
        healthy = await gateway.is_healthy(owner.org_id, provider_id)
    except GatewayPolicyError:
        raise HTTPException(403, "Provider is unavailable under the organization policy") from None
    return HealthView(provider_id=provider_id, reachable=healthy)
