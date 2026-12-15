import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.models.enums import DisputeStatus, ReasonCodeType
from app.schemas.operations import OperationsDashboardResponse
from app.services.operations_service import get_operations_dashboard

router = APIRouter(prefix="/operations", tags=["Operations Manager"])


@router.get(
    "/dashboard",
    response_model=OperationsDashboardResponse,
    summary="Get organization-wide operations metrics with filtering",
)
async def read_operations_dashboard(
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    status_filter: DisputeStatus | None = Query(default=None, alias="status"),
    reason_code: ReasonCodeType | None = Query(default=None),
    analyst_id: uuid.UUID | None = Query(default=None),
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.METRICS_READ_ORG)),
    db: AsyncSession = Depends(get_db),
) -> OperationsDashboardResponse:
    return await get_operations_dashboard(
        db,
        date_from=date_from,
        date_to=date_to,
        status_filter=status_filter,
        reason_code=reason_code,
        analyst_id=analyst_id,
    )
