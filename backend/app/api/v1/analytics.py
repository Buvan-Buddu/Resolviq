import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import (
    AuthenticatedPrincipal,
    Permission,
    require_permissions,
)
from app.database.session import get_db
from app.models.enums import DisputeStatus
from app.schemas.analytics_reports import (
    AnalyticsOverviewOut,
    DisputeAnalyticsOut,
    FinancialAnalyticsOut,
    SLAAnalyticsOut,
    WorkforceAnalyticsOut,
)
from app.services.analytics_service import (
    get_analytics_overview,
    get_dispute_analytics,
    get_financial_analytics,
    get_sla_analytics,
    get_workforce_analytics,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsOverviewOut)
async def analytics_overview(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    status_filter: DisputeStatus | None = Query(default=None, alias="status"),
    reason_code_id: uuid.UUID | None = Query(default=None),
    analyst_id: uuid.UUID | None = Query(default=None),
    _: AuthenticatedPrincipal = Depends(require_permissions(Permission.METRICS_READ_ORG)),
    db: AsyncSession = Depends(get_db),
) -> AnalyticsOverviewOut:
    return await get_analytics_overview(
        db,
        start_date=start_date,
        end_date=end_date,
        status_filter=status_filter,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
    )


@router.get("/disputes", response_model=DisputeAnalyticsOut)
async def dispute_analytics(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    status_filter: DisputeStatus | None = Query(default=None, alias="status"),
    reason_code_id: uuid.UUID | None = Query(default=None),
    analyst_id: uuid.UUID | None = Query(default=None),
    _: AuthenticatedPrincipal = Depends(require_permissions(Permission.METRICS_READ_ORG)),
    db: AsyncSession = Depends(get_db),
) -> DisputeAnalyticsOut:
    return await get_dispute_analytics(
        db,
        start_date=start_date,
        end_date=end_date,
        status_filter=status_filter,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
    )


@router.get("/sla", response_model=SLAAnalyticsOut)
async def sla_analytics(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    reason_code_id: uuid.UUID | None = Query(default=None),
    analyst_id: uuid.UUID | None = Query(default=None),
    _: AuthenticatedPrincipal = Depends(require_permissions(Permission.METRICS_READ_ORG)),
    db: AsyncSession = Depends(get_db),
) -> SLAAnalyticsOut:
    return await get_sla_analytics(
        db,
        start_date=start_date,
        end_date=end_date,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
    )


@router.get("/financial", response_model=FinancialAnalyticsOut)
async def financial_analytics(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    _: AuthenticatedPrincipal = Depends(require_permissions(Permission.METRICS_READ_ORG)),
    db: AsyncSession = Depends(get_db),
) -> FinancialAnalyticsOut:
    return await get_financial_analytics(
        db,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/workforce", response_model=WorkforceAnalyticsOut)
async def workforce_analytics(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    _: AuthenticatedPrincipal = Depends(require_permissions(Permission.METRICS_READ_ORG)),
    db: AsyncSession = Depends(get_db),
) -> WorkforceAnalyticsOut:
    return await get_workforce_analytics(
        db,
        start_date=start_date,
        end_date=end_date,
    )
