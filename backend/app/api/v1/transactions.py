import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthenticatedPrincipal, Permission, require_permissions
from app.database.session import get_db
from app.schemas.portal import (
    PaginatedTransactionsResponse,
    TransactionEligibilityResponse,
    TransactionListItemResponse,
)
from app.services.cardholder_service import (
    get_cardholder_transaction,
    get_transaction_eligibility,
    list_cardholder_transactions,
)

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get(
    "",
    response_model=PaginatedTransactionsResponse,
    summary="Search and filter cardholder transactions",
)
async def list_transactions(
    merchant: str | None = Query(default=None, max_length=100),
    card_id: uuid.UUID | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    min_amount: Decimal | None = Query(default=None, ge=0),
    max_amount: Decimal | None = Query(default=None, ge=0),
    sort_by: str = Query(default="posting_date", pattern="^(posting_date|transaction_date|amount|merchant_name)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.TRANSACTIONS_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedTransactionsResponse:
    return await list_cardholder_transactions(
        db,
        principal,
        merchant=merchant,
        card_id=card_id,
        date_from=date_from,
        date_to=date_to,
        min_amount=min_amount,
        max_amount=max_amount,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{transaction_id}",
    response_model=TransactionListItemResponse,
    summary="Get transaction detail",
)
async def get_transaction(
    transaction_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.TRANSACTIONS_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> TransactionListItemResponse:
    _, item = await get_cardholder_transaction(db, principal, transaction_id)
    return item


@router.get(
    "/{transaction_id}/dispute-eligibility",
    response_model=TransactionEligibilityResponse,
    summary="Check 120-day and status dispute eligibility for a transaction",
)
async def check_transaction_eligibility(
    transaction_id: uuid.UUID,
    principal: AuthenticatedPrincipal = Depends(require_permissions(Permission.TRANSACTIONS_READ_OWN)),
    db: AsyncSession = Depends(get_db),
) -> TransactionEligibilityResponse:
    return await get_transaction_eligibility(db, principal, transaction_id)
