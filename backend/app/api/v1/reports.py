import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import (
    AuthenticatedPrincipal,
    Permission,
    require_permissions,
)
from app.database.session import get_db
from app.schemas.analytics_reports import ReportPreviewResponse, ReportType
from app.services.csv_export_service import export_report_csv_stream
from app.services.reporting_service import REPORT_TITLES, generate_report_rows

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/types")
async def list_report_types(
    _: AuthenticatedPrincipal = Depends(require_permissions(Permission.REPORTS_READ_OPERATIONAL)),
) -> list[dict[str, str]]:
    return [{"type": rt.value, "title": REPORT_TITLES[rt]} for rt in ReportType]


@router.get("/{report_type}/preview", response_model=ReportPreviewResponse)
async def preview_report(
    report_type: ReportType,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    reason_code_id: uuid.UUID | None = Query(default=None),
    analyst_id: uuid.UUID | None = Query(default=None),
    supervisor_id: uuid.UUID | None = Query(default=None),
    financial_status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _: AuthenticatedPrincipal = Depends(require_permissions(Permission.REPORTS_READ_OPERATIONAL)),
    db: AsyncSession = Depends(get_db),
) -> ReportPreviewResponse:
    return await generate_report_rows(
        db,
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
        status_filter=status_filter,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
        supervisor_id=supervisor_id,
        financial_status=financial_status,
        page=page,
        page_size=page_size,
    )


@router.get("/{report_type}/export")
async def export_report_csv(
    report_type: ReportType,
    request: Request,
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    reason_code_id: uuid.UUID | None = Query(default=None),
    analyst_id: uuid.UUID | None = Query(default=None),
    supervisor_id: uuid.UUID | None = Query(default=None),
    financial_status: str | None = Query(default=None),
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.REPORTS_READ_OPERATIONAL)),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    stream = await export_report_csv_stream(
        db,
        actor_id=principal.user.id,
        request=request,
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
        status_filter=status_filter,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
        supervisor_id=supervisor_id,
        financial_status=financial_status,
    )
    filename = f"{report_type.value.lower()}_report.csv"
    return StreamingResponse(
        stream,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
