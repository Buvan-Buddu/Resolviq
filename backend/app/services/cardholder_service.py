import math
import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.rbac import AuthenticatedPrincipal
from app.models.card import Card, Cardholder
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import OPEN_DISPUTE_STATUSES, DisputeStatus
from app.models.transaction import Transaction
from app.schemas.portal import (
    CardholderDashboardResponse,
    CardSummaryResponse,
    DisputeListItemResponse,
    PaginatedTransactionsResponse,
    ReasonCodeDetailResponse,
    TransactionEligibilityResponse,
    TransactionListItemResponse,
)
from app.services.eligibility_service import evaluate_transaction_eligibility


def _require_cardholder_profile(principal: AuthenticatedPrincipal) -> Cardholder:
    if principal.user.cardholder_profile is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cardholder profile is required for this endpoint.",
        )
    return principal.user.cardholder_profile


def _to_transaction_item(
    tx: Transaction,
    open_dispute: DisputeCase | None,
) -> TransactionListItemResponse:
    elig = evaluate_transaction_eligibility(tx, open_dispute)
    return TransactionListItemResponse(
        id=tx.id,
        card_id=tx.card_id,
        card_last_four=tx.card.last_four,
        external_tx_ref=tx.external_tx_ref,
        merchant_name=tx.merchant_name,
        merchant_category_code=tx.merchant_category_code,
        merchant_country=tx.merchant_country,
        amount=tx.amount,
        currency=tx.currency,
        transaction_date=tx.transaction_date,
        posting_date=tx.posting_date,
        status=tx.status,
        eligible=elig.eligible,
        eligibility_reason=elig.reason,
        days_since_posting=elig.days_since_posting,
    )


async def _get_open_disputes_by_tx_ids(
    db: AsyncSession,
    tx_ids: list[uuid.UUID],
) -> dict[uuid.UUID, DisputeCase]:
    if not tx_ids:
        return {}
    stmt = select(DisputeCase).where(
        DisputeCase.transaction_id.in_(tx_ids),
        DisputeCase.status.in_(OPEN_DISPUTE_STATUSES),
    )
    rows = (await db.scalars(stmt)).all()
    return {row.transaction_id: row for row in rows}


async def list_cardholder_cards(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
) -> list[CardSummaryResponse]:
    cardholder = _require_cardholder_profile(principal)
    stmt = (
        select(Card)
        .where(Card.cardholder_id == cardholder.id)
        .order_by(Card.created_at.desc())
    )
    cards = (await db.scalars(stmt)).all()
    return [CardSummaryResponse.model_validate(c) for c in cards]


async def get_cardholder_card(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    card_id: uuid.UUID,
) -> CardSummaryResponse:
    cardholder = _require_cardholder_profile(principal)
    card = await db.scalar(select(Card).where(Card.id == card_id))
    if card is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Card not found.")
    if card.cardholder_id != cardholder.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: card belongs to another cardholder.",
        )
    return CardSummaryResponse.model_validate(card)


async def list_cardholder_transactions(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    *,
    merchant: str | None = None,
    card_id: uuid.UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    sort_by: str = "posting_date",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedTransactionsResponse:
    cardholder = _require_cardholder_profile(principal)

    base_stmt = (
        select(Transaction)
        .join(Card, Transaction.card_id == Card.id)
        .options(selectinload(Transaction.card))
        .where(Card.cardholder_id == cardholder.id)
    )
    count_stmt = (
        select(func.count(Transaction.id))
        .join(Card, Transaction.card_id == Card.id)
        .where(Card.cardholder_id == cardholder.id)
    )

    filters = []
    if merchant:
        filters.append(Transaction.merchant_name.ilike(f"%{merchant.strip()}%"))
    if card_id:
        filters.append(Transaction.card_id == card_id)
    if date_from:
        filters.append(Transaction.posting_date >= date_from)
    if date_to:
        filters.append(Transaction.posting_date <= date_to)
    if min_amount is not None:
        filters.append(Transaction.amount >= min_amount)
    if max_amount is not None:
        filters.append(Transaction.amount <= max_amount)

    for flt in filters:
        base_stmt = base_stmt.where(flt)
        count_stmt = count_stmt.where(flt)

    total = int((await db.scalar(count_stmt)) or 0)

    sort_columns = {
        "posting_date": Transaction.posting_date,
        "transaction_date": Transaction.transaction_date,
        "amount": Transaction.amount,
        "merchant_name": Transaction.merchant_name,
    }
    sort_col = sort_columns.get(sort_by, Transaction.posting_date)
    order_fn = asc if sort_order.lower() == "asc" else desc

    offset = (page - 1) * page_size
    txs = (await db.scalars(base_stmt.order_by(order_fn(sort_col)).offset(offset).limit(page_size))).all()
    open_map = await _get_open_disputes_by_tx_ids(db, [t.id for t in txs])

    items = [_to_transaction_item(tx, open_map.get(tx.id)) for tx in txs]
    total_pages = max(math.ceil(total / page_size), 1) if total > 0 else 1

    return PaginatedTransactionsResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


async def get_cardholder_transaction(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    transaction_id: uuid.UUID,
) -> tuple[Transaction, TransactionListItemResponse]:
    cardholder = _require_cardholder_profile(principal)
    tx = await db.scalar(
        select(Transaction)
        .options(selectinload(Transaction.card))
        .where(Transaction.id == transaction_id)
    )
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")
    if tx.card.cardholder_id != cardholder.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: transaction belongs to another cardholder.",
        )
    open_map = await _get_open_disputes_by_tx_ids(db, [tx.id])
    return tx, _to_transaction_item(tx, open_map.get(tx.id))


async def get_transaction_eligibility(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    transaction_id: uuid.UUID,
) -> TransactionEligibilityResponse:
    tx, _ = await get_cardholder_transaction(db, principal, transaction_id)
    open_map = await _get_open_disputes_by_tx_ids(db, [tx.id])
    elig = evaluate_transaction_eligibility(tx, open_map.get(tx.id))
    return TransactionEligibilityResponse(
        transaction_id=tx.id,
        eligible=elig.eligible,
        reason=elig.reason,
        days_since_posting=elig.days_since_posting,
        existing_open_dispute_id=elig.existing_open_dispute_id,
        existing_case_reference=elig.existing_case_reference,
    )


async def list_active_reason_codes(db: AsyncSession) -> list[ReasonCodeDetailResponse]:
    stmt = (
        select(ReasonCode)
        .options(selectinload(ReasonCode.sla_config))
        .where(ReasonCode.is_active.is_(True))
        .order_by(ReasonCode.display_name.asc())
    )
    rows = (await db.scalars(stmt)).all()
    return [
        ReasonCodeDetailResponse(
            id=rc.id,
            code=rc.code,
            display_name=rc.display_name,
            description=rc.description,
            is_active=rc.is_active,
            default_sla_days=rc.default_sla_days,
            sla_duration_hours=rc.sla_config.sla_duration_hours if rc.sla_config else None,
            warning_threshold_hours=rc.sla_config.warning_threshold_hours if rc.sla_config else None,
            evidence_requirements=rc.evidence_requirements,
            provisional_credit_eligible=rc.provisional_credit_eligible,
            provisional_credit_rules=rc.provisional_credit_rules,
        )
        for rc in rows
    ]


async def get_reason_code_detail(
    db: AsyncSession,
    reason_code_id: uuid.UUID,
) -> ReasonCodeDetailResponse:
    rc = await db.scalar(
        select(ReasonCode)
        .options(selectinload(ReasonCode.sla_config))
        .where(ReasonCode.id == reason_code_id)
    )
    if rc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reason code not found.")
    return ReasonCodeDetailResponse(
        id=rc.id,
        code=rc.code,
        display_name=rc.display_name,
        description=rc.description,
        is_active=rc.is_active,
        default_sla_days=rc.default_sla_days,
        sla_duration_hours=rc.sla_config.sla_duration_hours if rc.sla_config else None,
        warning_threshold_hours=rc.sla_config.warning_threshold_hours if rc.sla_config else None,
        evidence_requirements=rc.evidence_requirements,
        provisional_credit_eligible=rc.provisional_credit_eligible,
        provisional_credit_rules=rc.provisional_credit_rules,
    )


async def get_cardholder_dashboard(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
) -> CardholderDashboardResponse:
    cardholder = _require_cardholder_profile(principal)

    total_cards = int(
        (
            await db.scalar(
                select(func.count(Card.id)).where(Card.cardholder_id == cardholder.id)
            )
        )
        or 0
    )

    all_txs = (
        await db.scalars(
            select(Transaction)
            .join(Card, Transaction.card_id == Card.id)
            .options(selectinload(Transaction.card))
            .where(Card.cardholder_id == cardholder.id)
            .order_by(Transaction.posting_date.desc())
        )
    ).all()

    open_map = await _get_open_disputes_by_tx_ids(db, [t.id for t in all_txs])
    tx_items = [_to_transaction_item(tx, open_map.get(tx.id)) for tx in all_txs]
    eligible_count = sum(1 for item in tx_items if item.eligible)

    disputes = (
        await db.scalars(
            select(DisputeCase)
            .options(
                selectinload(DisputeCase.transaction),
                selectinload(DisputeCase.reason_code),
            )
            .where(DisputeCase.cardholder_id == cardholder.id)
            .order_by(DisputeCase.created_at.desc())
        )
    ).all()

    open_disputes_count = sum(1 for d in disputes if d.status in OPEN_DISPUTE_STATUSES)
    resolved_disputes_count = sum(
        1 for d in disputes if d.status in {DisputeStatus.RESOLVED, DisputeStatus.CLOSED}
    )

    recent_disputes = [
        DisputeListItemResponse(
            id=d.id,
            case_reference=d.case_reference,
            transaction_id=d.transaction_id,
            merchant_name=d.transaction.merchant_name,
            dispute_amount=d.dispute_amount,
            currency=d.currency,
            reason_code=d.reason_code.code,
            reason_display_name=d.reason_code.display_name,
            status=d.status,
            resolution_outcome=d.resolution_outcome,
            sla_started_at=d.sla_started_at,
            sla_due_at=d.sla_due_at,
            created_at=d.created_at,
        )
        for d in disputes[:5]
    ]

    return CardholderDashboardResponse(
        full_name=principal.user.full_name,
        total_cards=total_cards,
        total_recent_transactions=len(all_txs),
        eligible_transactions=eligible_count,
        open_disputes=open_disputes_count,
        resolved_disputes=resolved_disputes_count,
        recent_transactions=tx_items[:5],
        recent_disputes=recent_disputes,
    )
