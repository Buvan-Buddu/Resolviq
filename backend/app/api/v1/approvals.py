import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.models.enums import ApprovalStatus
from app.schemas.approval import (
    ApprovalDecisionRequest,
    ApprovalRequestResponse,
    DirectWriteOffRequest,
    WriteOffApprovalCreateRequest,
)
from app.schemas.financial import CreditLedgerEntryResponse
from app.services.approval_service import (
    create_write_off_approval_request,
    decide_approval_request,
    execute_below_threshold_write_off,
    get_approval_request_detail,
    list_approval_requests,
    process_approved_write_off,
)

router = APIRouter(prefix="/approvals", tags=["Supervisor Approvals & Write-Offs"])


@router.get("/threshold", summary="Get configured write-off supervisor approval threshold")
async def get_write_off_threshold(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
) -> dict[str, str]:
    return {"write_off_approval_threshold": str(settings.WRITE_OFF_APPROVAL_THRESHOLD)}


@router.post(
    "/write-offs",
    response_model=ApprovalRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a supervisor approval request for a write-off",
)
async def post_create_write_off_approval(
    payload: WriteOffApprovalCreateRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CREDITS_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> ApprovalRequestResponse:
    return await create_write_off_approval_request(db, principal, payload, request=request)


@router.get(
    "",
    response_model=list[ApprovalRequestResponse],
    summary="List approval requests (Supervisor/Admin/Operations)",
)
async def read_approvals(
    status_filter: ApprovalStatus | None = Query(default=None, alias="status"),
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.APPROVALS_REVIEW)),
    db: AsyncSession = Depends(get_db),
) -> list[ApprovalRequestResponse]:
    return await list_approval_requests(db, status_filter=status_filter)


@router.get(
    "/{approval_id}",
    response_model=ApprovalRequestResponse,
    summary="Get approval request details",
)
async def read_approval_detail(
    approval_id: uuid.UUID,
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CASES_READ_ASSIGNED)),
    db: AsyncSession = Depends(get_db),
) -> ApprovalRequestResponse:
    return await get_approval_request_detail(db, approval_id)


@router.post(
    "/{approval_id}/approve",
    response_model=ApprovalRequestResponse,
    summary="Approve a pending write-off request (Supervisor/Admin only)",
)
async def post_approve_request(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.APPROVALS_REVIEW)),
    db: AsyncSession = Depends(get_db),
) -> ApprovalRequestResponse:
    return await decide_approval_request(
        db,
        principal,
        approval_id,
        approve=True,
        decision_notes=payload.decision_notes,
        request=request,
    )


@router.post(
    "/{approval_id}/reject",
    response_model=ApprovalRequestResponse,
    summary="Reject a pending write-off request (Supervisor/Admin only)",
)
async def post_reject_request(
    approval_id: uuid.UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.APPROVALS_REVIEW)),
    db: AsyncSession = Depends(get_db),
) -> ApprovalRequestResponse:
    return await decide_approval_request(
        db,
        principal,
        approval_id,
        approve=False,
        decision_notes=payload.decision_notes,
        request=request,
    )


@router.post(
    "/{approval_id}/process-write-off",
    response_model=ApprovalRequestResponse,
    summary="Process an approved write-off exactly once",
)
async def post_process_approved_write_off(
    approval_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CREDITS_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> ApprovalRequestResponse:
    return await process_approved_write_off(db, principal, approval_id, request=request)


@router.post(
    "/write-offs/direct",
    response_model=CreditLedgerEntryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute a write-off directly when amount <= configured threshold",
)
async def post_direct_write_off(
    payload: DirectWriteOffRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CREDITS_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> CreditLedgerEntryResponse:
    ledger = await execute_below_threshold_write_off(
        db,
        principal,
        dispute_id=payload.dispute_id,
        amount=payload.amount,
        reason=payload.reason,
        request=request,
    )
    return CreditLedgerEntryResponse.model_validate(ledger)
