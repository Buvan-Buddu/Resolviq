from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status

from app.core.config import settings
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import OPEN_DISPUTE_STATUSES, ReasonCodeType, TransactionStatus
from app.models.transaction import Transaction


@dataclass(frozen=True)
class EligibilityResult:
    eligible: bool
    reason: str
    days_since_posting: int
    existing_open_dispute_id: str | None = None
    existing_case_reference: str | None = None


def evaluate_transaction_eligibility(
    transaction: Transaction,
    open_dispute: DisputeCase | None = None,
    *,
    now: datetime | None = None,
) -> EligibilityResult:
    """Evaluate 120-day posting-date rule, transaction status, and open-dispute status in UTC."""
    current_utc = now or datetime.now(timezone.utc)
    posting_utc = transaction.posting_date
    if posting_utc.tzinfo is None:
        posting_utc = posting_utc.replace(tzinfo=timezone.utc)

    days_since_posting = max((current_utc - posting_utc).days, 0)

    if open_dispute is not None and open_dispute.status in OPEN_DISPUTE_STATUSES:
        return EligibilityResult(
            eligible=False,
            reason=f"An open dispute ({open_dispute.case_reference}) already exists for this transaction.",
            days_since_posting=days_since_posting,
            existing_open_dispute_id=str(open_dispute.id),
            existing_case_reference=open_dispute.case_reference,
        )

    if transaction.status != TransactionStatus.POSTED:
        return EligibilityResult(
            eligible=False,
            reason=f"Only POSTED transactions can be disputed (current status: {transaction.status.value}).",
            days_since_posting=days_since_posting,
        )

    cutoff = current_utc - timedelta(days=settings.DISPUTE_ELIGIBILITY_DAYS)
    if posting_utc < cutoff:
        return EligibilityResult(
            eligible=False,
            reason=(
                f"Transaction posting date is {days_since_posting} days old, exceeding the "
                f"{settings.DISPUTE_ELIGIBILITY_DAYS}-day dispute eligibility window."
            ),
            days_since_posting=days_since_posting,
        )

    return EligibilityResult(
        eligible=True,
        reason="Transaction is eligible for dispute submission.",
        days_since_posting=days_since_posting,
    )


def validate_reason_specific_details(
    reason_code: ReasonCode,
    reason_details: dict[str, Any],
) -> None:
    """Validate reason-specific structured fields independently on the backend."""
    if reason_code.code == ReasonCodeType.GOODS_NOT_RECEIVED:
        expected_delivery = reason_details.get("expected_delivery_date")
        if not expected_delivery or not isinstance(expected_delivery, str):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="GOODS_NOT_RECEIVED requires 'expected_delivery_date' (YYYY-MM-DD).",
            )
        try:
            datetime.strptime(expected_delivery, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="'expected_delivery_date' must be in YYYY-MM-DD format.",
            )

        contact_date = reason_details.get("merchant_contact_date")
        if not contact_date or not isinstance(contact_date, str):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="GOODS_NOT_RECEIVED requires 'merchant_contact_date' (YYYY-MM-DD).",
            )

    elif reason_code.code == ReasonCodeType.INCORRECT_AMOUNT:
        agreed_amount = reason_details.get("agreed_amount")
        if agreed_amount is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="INCORRECT_AMOUNT requires 'agreed_amount'.",
            )

    elif reason_code.code == ReasonCodeType.CANCELLED_RECURRING:
        cancellation_date = reason_details.get("cancellation_date")
        if not cancellation_date or not isinstance(cancellation_date, str):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="CANCELLED_RECURRING requires 'cancellation_date' (YYYY-MM-DD).",
            )


def validate_required_evidence_items(
    reason_code: ReasonCode,
    provided_evidence_types: list[str],
) -> None:
    """Verify every required evidence type from ReasonCode configuration is provided."""
    required_reqs = [
        req for req in (reason_code.evidence_requirements or []) if req.get("required") is True
    ]
    provided_set = {t.strip().upper() for t in provided_evidence_types if t and t.strip()}
    missing = [
        req.get("label") or req.get("type")
        for req in required_reqs
        if str(req.get("type", "")).upper() not in provided_set
    ]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Missing required evidence: {', '.join(missing)}.",
        )
