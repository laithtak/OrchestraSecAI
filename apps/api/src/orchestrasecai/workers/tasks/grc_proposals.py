"""Leased, tenant-scoped cited proposal jobs with bounded recovery."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import or_, select

from orchestrasecai.ai.grc_gateway import Gateway
from orchestrasecai.ai.grc_gateway.budget import RedisBudget
from orchestrasecai.ai.grc_gateway.policy import load_deployment_policy
from orchestrasecai.ai.grc_gateway.tenant import load_tenant_policy
from orchestrasecai.api.schemas import UserOut
from orchestrasecai.api.services.audit import log_audit
from orchestrasecai.api.v1.grc_proposals import generate_proposal
from orchestrasecai.persistence.session import async_session_factory
from orchestrasecai.persistence.tables.core import User, UserRole
from orchestrasecai.persistence.tables.grc_proposal import GrcProposal
from orchestrasecai.security.grc_permissions import CONCLUSIONS_WRITE
from orchestrasecai.security.rbac import require_permission

LEASE = timedelta(minutes=3)
MAX_ATTEMPTS = 2


async def run_grc_proposal_task(ctx, proposal_id: str) -> bool:
    job_id = UUID(proposal_id)
    now = datetime.now(UTC)
    lease = uuid4()
    async with async_session_factory.begin() as db:
        record = await db.scalar(
            select(GrcProposal).where(GrcProposal.id == job_id).with_for_update()
        )
        if record is None or record.status not in {"queued", "running"}:
            return False
        if record.status == "running" and record.lease_until > now:
            return False
        if record.attempts >= MAX_ATTEMPTS:
            record.status = "failed"
            record.finished_at = now
            record.error_code = "attempts_exhausted"
            record.lease_token = None
            record.lease_until = None
            return False
        record.status = "running"
        record.started_at = now
        record.attempts += 1
        record.lease_token = lease
        record.lease_until = now + LEASE
        org_id = record.org_id
        requester_id = record.requested_by
        assessment_id = record.assessment_id
        control_id = record.control_id
        query = record.query

    async def reload_actor(db):
        actor = await db.get(User, requester_id)
        if actor is None or not actor.is_active or actor.org_id != org_id:
            raise HTTPException(403, "Proposal requester is no longer authorized")
        require_permission(UserRole(actor.role), CONCLUSIONS_WRITE)
        return UserOut(id=actor.id, email=actor.email, role=actor.role.value, org_id=actor.org_id)

    try:
        async with async_session_factory() as db:
            user = await reload_actor(db)
            gateway = Gateway(
                load_deployment_policy(), RedisBudget(ctx["redis"]), load_tenant_policy
            )
            await generate_proposal(
                assessment_id,
                control_id,
                query,
                db,
                user,
                gateway,
                reload_actor,
                queued=(job_id, lease),
            )
            await db.commit()
        return True
    except Exception as error:  # noqa: BLE001 - persist bounded failure without leaking provider details
        async with async_session_factory.begin() as db:
            record = await db.scalar(
                select(GrcProposal)
                .where(
                    GrcProposal.id == job_id,
                    GrcProposal.lease_token == lease,
                    GrcProposal.status == "running",
                )
                .with_for_update()
            )
            if record is None:
                return False
            record.status = "failed" if record.attempts >= MAX_ATTEMPTS else "queued"
            record.finished_at = datetime.now(UTC) if record.status == "failed" else None
            record.lease_token = None
            record.lease_until = None
            record.error_code = type(error).__name__
            await log_audit(
                db,
                org_id,
                requester_id,
                "grc.proposal.job_failed",
                "grc_proposal",
                proposal_id,
                metadata={"attempt": record.attempts, "error_code": record.error_code},
            )
        return False


async def reconcile_grc_proposal_jobs_task(ctx) -> int:
    now = datetime.now(UTC)
    async with async_session_factory() as db:
        records = await db.execute(
            select(GrcProposal.id, GrcProposal.attempts)
            .where(
                or_(
                    GrcProposal.status == "queued",
                    (GrcProposal.status == "running") & (GrcProposal.lease_until <= now),
                )
            )
            .order_by(GrcProposal.created_at, GrcProposal.id)
            .limit(50)
        )
        pending = list(records)
    for proposal_id, attempts in pending:
        await ctx["redis"].enqueue_job(
            "run_grc_proposal_task",
            str(proposal_id),
            _job_id=f"grc:{proposal_id}:{attempts + 1}",
        )
    return len(pending)
