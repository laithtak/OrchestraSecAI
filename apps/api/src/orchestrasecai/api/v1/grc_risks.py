"""Tenant-scoped, human-owned risk register."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from orchestrasecai.api.deps import require_perm
from orchestrasecai.api.schemas import UserOut
from orchestrasecai.persistence.session import get_db
from orchestrasecai.persistence.tables.core import ScanTarget, User
from orchestrasecai.persistence.tables.grc import GrcAssessment
from orchestrasecai.persistence.tables.grc_risk import GrcRisk, GrcRiskEvent
from orchestrasecai.security import grc_permissions as perms

router = APIRouter(prefix="/grc/risks", tags=["grc-risks"])
DB = Annotated[AsyncSession, Depends(get_db)]
Reader = Annotated[UserOut, Depends(require_perm(perms.RISKS_READ))]
Writer = Annotated[UserOut, Depends(require_perm(perms.RISKS_WRITE))]
Acceptor = Annotated[UserOut, Depends(require_perm(perms.RISKS_ACCEPT))]
AuditReader = Annotated[UserOut, Depends(require_perm(perms.AUDIT_READ))]


class RiskInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)
    owner_id: UUID
    asset_id: UUID | None = None
    assessment_id: UUID | None = None
    likelihood: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    residual_likelihood: int = Field(ge=1, le=5)
    residual_impact: int = Field(ge=1, le=5)
    treatment: str = Field(min_length=1, max_length=4000)


class RiskUpdate(RiskInput):
    expected_version: int = Field(ge=1)


class RiskAcceptance(BaseModel):
    expected_version: int = Field(ge=1)
    rationale: str = Field(min_length=1, max_length=2000)
    expires_at: datetime


class RiskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    description: str
    owner_id: UUID
    asset_id: UUID | None = None
    assessment_id: UUID | None = None
    likelihood: int
    impact: int
    residual_likelihood: int
    residual_impact: int
    inherent_score: int
    residual_score: int
    treatment: str
    version: int
    accepted_by: UUID | None
    acceptance_rationale: str | None
    acceptance_expires_at: datetime | None
    acceptance_current: bool
    created_at: datetime
    updated_at: datetime


def output(risk: GrcRisk) -> RiskOut:
    return RiskOut(
        id=risk.id,
        title=risk.title,
        description=risk.description,
        owner_id=risk.owner_id,
        asset_id=risk.asset_id,
        assessment_id=risk.assessment_id,
        likelihood=risk.likelihood,
        impact=risk.impact,
        residual_likelihood=risk.residual_likelihood,
        residual_impact=risk.residual_impact,
        inherent_score=risk.likelihood * risk.impact,
        residual_score=risk.residual_likelihood * risk.residual_impact,
        treatment=risk.treatment,
        version=risk.version,
        accepted_by=risk.accepted_by,
        acceptance_rationale=risk.acceptance_rationale,
        acceptance_expires_at=risk.acceptance_expires_at,
        acceptance_current=bool(
            risk.accepted_by
            and risk.acceptance_expires_at
            and risk.acceptance_expires_at > datetime.now(UTC)
        ),
        created_at=risk.created_at,
        updated_at=risk.updated_at,
    )


async def owned_risk(
    db: AsyncSession, risk_id: UUID, org_id: UUID, *, lock: bool = False
) -> GrcRisk:
    statement = select(GrcRisk).where(GrcRisk.id == risk_id, GrcRisk.org_id == org_id)
    if lock:
        statement = statement.with_for_update()
    risk = await db.scalar(statement)
    if risk is None:
        raise HTTPException(404, "Risk not found")
    return risk


async def valid_links(db: AsyncSession, body: RiskInput, org_id: UUID) -> None:
    if body.asset_id and not await db.scalar(
        select(ScanTarget.id).where(ScanTarget.id == body.asset_id, ScanTarget.org_id == org_id)
    ):
        raise HTTPException(404, "Risk asset not found")
    if body.assessment_id and not await db.scalar(
        select(GrcAssessment.id).where(
            GrcAssessment.id == body.assessment_id, GrcAssessment.org_id == org_id
        )
    ):
        raise HTTPException(404, "Risk assessment not found")


async def valid_owner(db: AsyncSession, owner_id: UUID, org_id: UUID) -> None:
    if not await db.scalar(
        select(User.id).where(User.id == owner_id, User.org_id == org_id, User.is_active.is_(True))
    ):
        raise HTTPException(404, "Risk owner not found")


@router.post("", response_model=RiskOut, status_code=201)
async def create_risk(body: RiskInput, db: DB, user: Writer) -> RiskOut:
    await valid_owner(db, body.owner_id, user.org_id)
    await valid_links(db, body, user.org_id)
    risk = GrcRisk(org_id=user.org_id, created_by=user.id, **body.model_dump())
    db.add(risk)
    await db.flush()
    db.add(
        GrcRiskEvent(
            org_id=user.org_id,
            risk_id=risk.id,
            version=1,
            action="created",
            actor_id=user.id,
            snapshot=output(risk).model_dump(mode="json", exclude={"acceptance_current"}),
        )
    )
    await db.commit()
    await db.refresh(risk)
    return output(risk)


@router.get("", response_model=list[RiskOut])
async def list_risks(
    db: DB, user: Reader, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)
) -> list[RiskOut]:
    rows = await db.scalars(
        select(GrcRisk)
        .where(GrcRisk.org_id == user.org_id)
        .order_by(GrcRisk.created_at.desc(), GrcRisk.id)
        .offset(offset)
        .limit(limit)
    )
    return [output(risk) for risk in rows]


@router.get("/{risk_id}", response_model=RiskOut)
async def get_risk(risk_id: UUID, db: DB, user: Reader) -> RiskOut:
    return output(await owned_risk(db, risk_id, user.org_id))


@router.put("/{risk_id}", response_model=RiskOut)
async def update_risk(risk_id: UUID, body: RiskUpdate, db: DB, user: Writer) -> RiskOut:
    risk = await owned_risk(db, risk_id, user.org_id, lock=True)
    if risk.version != body.expected_version:
        raise HTTPException(409, "Risk version changed")
    await valid_owner(db, body.owner_id, user.org_id)
    await valid_links(db, body, user.org_id)
    for key, value in body.model_dump(exclude={"expected_version"}).items():
        setattr(risk, key, value)
    risk.version += 1
    risk.accepted_by = None
    risk.acceptance_rationale = None
    risk.acceptance_expires_at = None
    db.add(
        GrcRiskEvent(
            org_id=user.org_id,
            risk_id=risk.id,
            version=risk.version,
            action="updated",
            actor_id=user.id,
            snapshot=output(risk).model_dump(mode="json", exclude={"acceptance_current"}),
        )
    )
    await db.commit()
    await db.refresh(risk)
    return output(risk)


@router.post("/{risk_id}/acceptance", response_model=RiskOut)
async def accept_risk(risk_id: UUID, body: RiskAcceptance, db: DB, user: Acceptor) -> RiskOut:
    if body.expires_at.tzinfo is None or body.expires_at <= datetime.now(UTC):
        raise HTTPException(422, "Acceptance expiry must be a future timezone-aware time")
    risk = await owned_risk(db, risk_id, user.org_id, lock=True)
    if risk.version != body.expected_version:
        raise HTTPException(409, "Risk version changed")
    risk.version += 1
    risk.accepted_by = user.id
    risk.acceptance_rationale = body.rationale
    risk.acceptance_expires_at = body.expires_at
    db.add(
        GrcRiskEvent(
            org_id=user.org_id,
            risk_id=risk.id,
            version=risk.version,
            action="accepted",
            actor_id=user.id,
            rationale=body.rationale,
            snapshot=output(risk).model_dump(mode="json", exclude={"acceptance_current"}),
        )
    )
    await db.commit()
    await db.refresh(risk)
    return output(risk)


class RiskEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version: int
    action: str
    actor_id: UUID
    rationale: str | None
    snapshot: dict
    created_at: datetime


@router.get("/{risk_id}/history", response_model=list[RiskEventOut])
async def risk_history(
    risk_id: UUID,
    db: DB,
    user: AuditReader,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
) -> list[RiskEventOut]:
    await owned_risk(db, risk_id, user.org_id)
    rows = await db.scalars(
        select(GrcRiskEvent)
        .where(GrcRiskEvent.risk_id == risk_id, GrcRiskEvent.org_id == user.org_id)
        .order_by(GrcRiskEvent.version)
        .offset(offset)
        .limit(limit)
    )
    return [RiskEventOut.model_validate(row) for row in rows]
