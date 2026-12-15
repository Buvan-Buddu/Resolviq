import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.schemas.analytics_reports import AuditLogListResponse
from app.services.reporting_service import list_audit_logs

router = APIRouter(prefix="/audit-logs", tags=["Audit"])


@router.get("", response_model=AuditLogListResponse)
async def get_audit_logs(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    actor_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _: AuthenticatedPrincipal = Depends(
        require_roles(
            RoleCode.DISPUTE_SUPERVISOR,
            RoleCode.OPERATIONS_MANAGER,
            RoleCode.ADMINISTRATOR,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> AuditLogListResponse:
    return await list_audit_logs(
        db,
        start_date=start_date,
        end_date=end_date,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        page=page,
        page_size=page_size,
    )
