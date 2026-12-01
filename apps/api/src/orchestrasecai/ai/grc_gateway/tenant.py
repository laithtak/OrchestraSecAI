"""Persistence adapter for organization model policy."""

from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select

from orchestrasecai.persistence.session import async_session_factory
from orchestrasecai.persistence.tables.core import Organization

from .policy import GatewayPolicyError, TenantPolicy

TENANT_AI_SETTINGS_KEY = "grc_ai"


def read_tenant_policy(settings: dict | None) -> TenantPolicy | None:
    saved = (settings or {}).get(TENANT_AI_SETTINGS_KEY)
    if saved is None:
        return None
    try:
        return TenantPolicy.model_validate(saved)
    except ValidationError:
        raise GatewayPolicyError("Organization AI settings require review") from None


async def load_tenant_policy(org_id: UUID) -> TenantPolicy | None:
    async with async_session_factory() as db:
        row = (
            await db.execute(select(Organization.settings).where(Organization.id == org_id))
        ).one_or_none()
        if row is None:
            raise GatewayPolicyError("Organization is unavailable")
        return read_tenant_policy(row.settings)
