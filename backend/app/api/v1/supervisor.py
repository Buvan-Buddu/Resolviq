import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.schemas.operations import (
    EscalationEventItem,
    SupervisorEscalateRequest,
    SupervisorOverviewResponse,
)
from app.services.operations_service import get_supervisor_overview, list_sla_escalations
from app.services.sla_automation_service import escalate_case_to_supervisor

router = APIRouter(prefix="/supervisor", tags=["Supervisor Workspace"])


@router.get(
    "/overview",
    response_model=SupervisorOverviewResponse,
    summary="Get supervisor team overview, approvals, SLA risks, and workload",
)
async def read_supervisor_overview(
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.APPROVALS_REVIEW)),
    db: AsyncSession = Depends(get_db),
) -> SupervisorOverviewResponse:
    return await get_supervisor_overview(db, principal)


@router.get(
    "/escalations",
    response_model=list[EscalationEventItem],
    summary="List SLA warning and breach escalation history",
)
async def read_supervisor_escalations(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.APPROVALS_REVIEW)),
    db: AsyncSession = Depends(get_db),
) -> list[EscalationEventItem]:
    return await list_sla_escalations(db)


@router.post(
    "/cases/{case_id}/escalate",
    summary="Manually escalate a case to supervisor attention",
)
async def post_supervisor_escalate(
    case_id: uuid.UUID,
    payload: SupervisorEscalateRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.APPROVALS_REVIEW)),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    ev = await escalate_case_to_supervisor(
        db,
        dispute_id=case_id,
        actor_id=principal.user.id,
        notes=payload.notes,
        request=request,
    )
    return {"sla_event_id": str(ev.id), "event_type": ev.event_type.value}
