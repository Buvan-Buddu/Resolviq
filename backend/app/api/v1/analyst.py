import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.models.enums import DisputeStatus, ReasonCodeType
from app.schemas.analyst import (
    AnalystCaseDetailResponse,
    AnalystCaseQueueItem,
    AnalystDashboardResponse,
    AnalystSummaryResponse,
    CaseAssignRequest,
    CaseNoteCreate,
    CaseNoteResponse,
    CaseTransitionRequest,
    InformationRequestCreate,
    InformationRequestResponse,
    PaginatedAnalystQueueResponse,
)
from app.services.analyst_service import (
    add_internal_note,
    assign_case,
    download_analyst_evidence,
    get_analyst_case_detail,
    get_analyst_dashboard,
    get_team_workload,
    list_analyst_cases,
    list_internal_notes,
    list_unassigned_cases,
    request_additional_information,
    transition_case,
)

router = APIRouter(prefix="/analyst", tags=["Analyst Workspace"])


@router.get(
    "/dashboard",
    response_model=AnalystDashboardResponse,
    summary="Get analyst/supervisor dashboard metrics",
)
async def read_analyst_dashboard(
    analyst_id: uuid.UUID | None = Query(default=None),
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
    db: AsyncSession = Depends(get_db),
) -> AnalystDashboardResponse:
    return await get_analyst_dashboard(db, principal, analyst_id=analyst_id)


@router.get(
    "/team-workload",
    response_model=list[AnalystSummaryResponse],
    summary="List active analysts and their current case workloads",
)
async def read_team_workload(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_TEAM)),
    db: AsyncSession = Depends(get_db),
) -> list[AnalystSummaryResponse]:
    return await get_team_workload(db)


@router.get(
    "/cases/unassigned",
    response_model=list[AnalystCaseQueueItem],
    summary="List unassigned dispute cases",
)
async def read_unassigned_cases(
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
    db: AsyncSession = Depends(get_db),
) -> list[AnalystCaseQueueItem]:
    return await list_unassigned_cases(db, principal)


@router.get(
    "/cases",
    response_model=PaginatedAnalystQueueResponse,
    summary="List analyst case queue prioritized by least SLA remaining",
)
async def read_analyst_cases(
    search: str | None = Query(default=None, max_length=100),
    status_filter: DisputeStatus | None = Query(default=None, alias="status"),
    reason_code: ReasonCodeType | None = Query(default=None),
    assignment: str | None = Query(default=None, pattern="^(unassigned|mine|assigned)$"),
    sla_status: str | None = Query(default=None, pattern="^(ON_TRACK|AT_RISK|BREACHED)$"),
    created_from: datetime | None = Query(default=None),
    created_to: datetime | None = Query(default=None),
    sort_by: str = Query(default="sla_remaining", pattern="^(sla_remaining|oldest|amount)$"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedAnalystQueueResponse:
    return await list_analyst_cases(
        db,
        principal,
        search=search,
        status_filter=status_filter,
        reason_code=reason_code,
        assignment=assignment,
        sla_status=sla_status,
        created_from=created_from,
        created_to=created_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/cases/{case_id}",
    response_model=AnalystCaseDetailResponse,
    summary="Get full analyst investigation view for a case",
)
async def read_analyst_case_detail(
    case_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
    db: AsyncSession = Depends(get_db),
) -> AnalystCaseDetailResponse:
    return await get_analyst_case_detail(db, principal, case_id)


@router.post(
    "/cases/{case_id}/assign",
    response_model=AnalystCaseDetailResponse,
    summary="Assign an unassigned case to an eligible analyst",
)
async def assign_analyst_case(
    case_id: uuid.UUID,
    payload: CaseAssignRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> AnalystCaseDetailResponse:
    return await assign_case(
        db,
        principal,
        case_id,
        payload.analyst_id,
        reason=payload.reason,
        is_reassignment=False,
        request=request,
    )


@router.post(
    "/cases/{case_id}/reassign",
    response_model=AnalystCaseDetailResponse,
    summary="Reassign a case to another analyst (Supervisor/Admin only)",
)
async def reassign_analyst_case(
    case_id: uuid.UUID,
    payload: CaseAssignRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_REASSIGN)),
    db: AsyncSession = Depends(get_db),
) -> AnalystCaseDetailResponse:
    return await assign_case(
        db,
        principal,
        case_id,
        payload.analyst_id,
        reason=payload.reason,
        is_reassignment=True,
        request=request,
    )


@router.post(
    "/cases/{case_id}/notes",
    response_model=CaseNoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an internal analyst note to a case",
)
async def create_case_note(
    case_id: uuid.UUID,
    payload: CaseNoteCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_NOTE_ADD)),
    db: AsyncSession = Depends(get_db),
) -> CaseNoteResponse:
    return await add_internal_note(db, principal, case_id, payload.content, request=request)


@router.get(
    "/cases/{case_id}/notes",
    response_model=list[CaseNoteResponse],
    summary="List internal notes for a case",
)
async def read_case_notes(
    case_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
    db: AsyncSession = Depends(get_db),
) -> list[CaseNoteResponse]:
    return await list_internal_notes(db, principal, case_id)


@router.post(
    "/cases/{case_id}/transition",
    response_model=AnalystCaseDetailResponse,
    summary="Perform an authorized case lifecycle transition",
)
async def perform_case_transition(
    case_id: uuid.UUID,
    payload: CaseTransitionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> AnalystCaseDetailResponse:
    return await transition_case(db, principal, case_id, payload, request=request)


@router.post(
    "/cases/{case_id}/request-information",
    response_model=InformationRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Request additional information from the cardholder",
)
async def post_request_information(
    case_id: uuid.UUID,
    payload: InformationRequestCreate,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> InformationRequestResponse:
    return await request_additional_information(db, principal, case_id, payload, request=request)


@router.get(
    "/cases/{case_id}/evidence/{evidence_id}/download",
    summary="Download case evidence file as authorized analyst/supervisor",
)
async def analyst_download_evidence(
    case_id: uuid.UUID,
    evidence_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
    db: AsyncSession = Depends(get_db),
) -> Response:
    evidence, content = await download_analyst_evidence(db, principal, case_id, evidence_id)
    return Response(
        content=content,
        media_type=evidence.file_type,
        headers={
            "Content-Disposition": f'attachment; filename="{evidence.file_name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
