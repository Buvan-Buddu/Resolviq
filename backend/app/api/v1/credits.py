import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import (
    AuthenticatedPrincipal,
    Permission,
    require_authenticated_user,
    require_permissions,
)
from app.database.session import get_db
from app.models.financial import CreditLedger
from app.schemas.financial import (
    CreditEligibilityResponse,
    CreditHistoryResponse,
    CreditLedgerEntryResponse,
    FinancialReconciliationResponse,
    ProvisionalCreditRequestCreate,
    ProvisionalCreditResponse,
)
from app.services.financial_service import (
    evaluate_credit_eligibility,
    get_credit_by_dispute,
    get_credit_history,
    list_all_credits,
    process_provisional_credit,
    request_provisional_credit,
    reverse_provisional_credit,
    run_financial_reconciliation,
)

router = APIRouter(prefix="/credits", tags=["Provisional Credits & Ledger"])


@router.get(
    "/reconciliation",
    response_model=FinancialReconciliationResponse,
    summary="Run financial reconciliation across credits and ledger entries",
)
async def get_financial_reconciliation(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.RECONCILIATION_READ)),
    db: AsyncSession = Depends(get_db),
) -> FinancialReconciliationResponse:
    return await run_financial_reconciliation(db)


@router.get(
    "/ledger",
    response_model=list[CreditLedgerEntryResponse],
    summary="List append-only credit ledger entries (Operations/Admin/Analyst)",
)
async def list_credit_ledger(
    _principal: AuthenticatedPrincipal = Depends(
        require_permissions(Permission.RECONCILIATION_READ)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[CreditLedgerEntryResponse]:
    rows = (await db.scalars(select(CreditLedger).order_by(CreditLedger.created_at.desc()))).all()
    return [CreditLedgerEntryResponse.model_validate(r) for r in rows]


@router.get(
    "/eligibility/{dispute_id}",
    response_model=CreditEligibilityResponse,
    summary="Evaluate provisional credit eligibility for a dispute",
)
async def read_credit_eligibility(
    dispute_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> CreditEligibilityResponse:
    return await evaluate_credit_eligibility(db, principal, dispute_id)


@router.post(
    "/{dispute_id}/request",
    response_model=ProvisionalCreditResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Request provisional credit for an eligible dispute",
)
async def post_credit_request(
    dispute_id: uuid.UUID,
    request: Request,
    payload: ProvisionalCreditRequestCreate | None = None,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CREDITS_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> ProvisionalCreditResponse:
    return await request_provisional_credit(
        db,
        principal,
        dispute_id,
        idempotency_key=payload.idempotency_key if payload else None,
        request=request,
    )


@router.get(
    "",
    response_model=list[ProvisionalCreditResponse],
    summary="List all provisional credits (Analyst/Supervisor/Ops/Admin)",
)
async def read_all_credits(
    _principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CREDITS_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> list[ProvisionalCreditResponse]:
    return await list_all_credits(db)


@router.get(
    "/{dispute_id}",
    response_model=ProvisionalCreditResponse | None,
    summary="Get provisional credit record for a dispute",
)
async def read_dispute_credit(
    dispute_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> ProvisionalCreditResponse | None:
    return await get_credit_by_dispute(db, principal, dispute_id)


@router.post(
    "/{credit_id}/process",
    response_model=ProvisionalCreditResponse,
    summary="Process provisional credit through Card Management adapter",
)
async def post_process_credit(
    credit_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CREDITS_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> ProvisionalCreditResponse:
    return await process_provisional_credit(
        db,
        actor_id=principal.user.id,
        credit_id=credit_id,
        request=request,
    )


@router.post(
    "/{credit_id}/reverse",
    response_model=ProvisionalCreditResponse,
    summary="Reverse a posted provisional credit after merchant win",
)
async def post_reverse_credit(
    credit_id: uuid.UUID,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.CREDITS_OPERATE)),
    db: AsyncSession = Depends(get_db),
) -> ProvisionalCreditResponse:
    return await reverse_provisional_credit(
        db,
        actor_id=principal.user.id,
        credit_id=credit_id,
        request=request,
    )


@router.get(
    "/{credit_id}/history",
    response_model=CreditHistoryResponse,
    summary="Get provisional credit and append-only ledger history",
)
async def read_credit_history(
    credit_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> CreditHistoryResponse:
    return await get_credit_history(db, principal, credit_id)
