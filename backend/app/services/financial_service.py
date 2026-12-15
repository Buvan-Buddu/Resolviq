import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.rbac import AuthenticatedPrincipal
from app.integrations.card_management import card_management_adapter
from app.models.card import Cardholder
from app.models.case_management import CaseAction
from app.models.dispute import DisputeCase
from app.models.enums import (
    CaseActionType,
    CreditLedgerEntryType,
    DisputeStatus,
    NotificationType,
    ProvisionalCreditStatus,
    ResolutionOutcome,
    RoleCode,
)
from app.models.financial import CreditLedger, ProvisionalCredit
from app.models.transaction import Transaction
from app.schemas.financial import (
    CreditEligibilityResponse,
    CreditHistoryResponse,
    CreditLedgerEntryResponse,
    FinancialReconciliationResponse,
    ProvisionalCreditResponse,
    ReconciliationMismatchItem,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_in_app_notification

DEFAULT_CREDIT_THRESHOLD = Decimal("5000.00")


def _extract_threshold(dispute: DisputeCase) -> Decimal | None:
    rules = dispute.reason_code.provisional_credit_rules or {}
    raw = rules.get("max_auto_amount") or rules.get("requires_supervisor_approval_above")
    if raw is not None:
        return Decimal(str(raw))
    return DEFAULT_CREDIT_THRESHOLD if dispute.reason_code.provisional_credit_eligible else None


def _ensure_credit_read_access(
    principal: AuthenticatedPrincipal,
    dispute: DisputeCase,
) -> None:
    if RoleCode.CARDHOLDER in principal.roles and len(principal.roles) == 1:
        if (
            principal.user.cardholder_profile is None
            or dispute.cardholder_id != principal.user.cardholder_profile.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: cannot view another cardholder's credit details.",
            )


async def _load_dispute_for_credit(db: AsyncSession, dispute_id: uuid.UUID) -> DisputeCase:
    dispute = await db.scalar(
        select(DisputeCase)
        .options(
            selectinload(DisputeCase.reason_code),
            selectinload(DisputeCase.cardholder),
            selectinload(DisputeCase.transaction).selectinload(Transaction.card),
            selectinload(DisputeCase.provisional_credits),
        )
        .where(DisputeCase.id == dispute_id)
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    return dispute


async def evaluate_credit_eligibility(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
) -> CreditEligibilityResponse:
    dispute = await _load_dispute_for_credit(db, dispute_id)
    _ensure_credit_read_access(principal, dispute)

    threshold = _extract_threshold(dispute)
    existing = dispute.provisional_credits[0] if dispute.provisional_credits else None

    if existing is not None:
        status_map = {
            ProvisionalCreditStatus.REQUESTED: "REQUESTED",
            ProvisionalCreditStatus.APPROVED: "REQUESTED",
            ProvisionalCreditStatus.POSTED: "POSTED",
            ProvisionalCreditStatus.REVERSED: "REVERSED",
            ProvisionalCreditStatus.FAILED: "FAILED",
            ProvisionalCreditStatus.REJECTED: "NOT_ELIGIBLE",
        }
        return CreditEligibilityResponse(
            dispute_id=dispute.id,
            dispute_reference=dispute.case_reference,
            dispute_amount=dispute.dispute_amount,
            currency=dispute.currency,
            reason_code=dispute.reason_code.code,
            eligibility_status=status_map[existing.status],  # type: ignore[arg-type]
            configured_threshold=threshold,
            explanation=f"Provisional credit already exists with status {existing.status.value}.",
            existing_credit_id=existing.id,
            existing_credit_status=existing.status,
        )

    if dispute.status == DisputeStatus.CLOSED:
        return CreditEligibilityResponse(
            dispute_id=dispute.id,
            dispute_reference=dispute.case_reference,
            dispute_amount=dispute.dispute_amount,
            currency=dispute.currency,
            reason_code=dispute.reason_code.code,
            eligibility_status="NOT_ELIGIBLE",
            configured_threshold=threshold,
            explanation="Closed disputes are not eligible for provisional credit.",
        )

    if not dispute.reason_code.provisional_credit_eligible:
        return CreditEligibilityResponse(
            dispute_id=dispute.id,
            dispute_reference=dispute.case_reference,
            dispute_amount=dispute.dispute_amount,
            currency=dispute.currency,
            reason_code=dispute.reason_code.code,
            eligibility_status="NOT_ELIGIBLE",
            configured_threshold=threshold,
            explanation=f"Reason code {dispute.reason_code.code.value} is not eligible for provisional credit.",
        )

    if threshold is not None and dispute.dispute_amount >= threshold:
        return CreditEligibilityResponse(
            dispute_id=dispute.id,
            dispute_reference=dispute.case_reference,
            dispute_amount=dispute.dispute_amount,
            currency=dispute.currency,
            reason_code=dispute.reason_code.code,
            eligibility_status="NOT_ELIGIBLE",
            configured_threshold=threshold,
            explanation=(
                f"Dispute amount {dispute.dispute_amount} meets or exceeds configured threshold {threshold}."
            ),
        )

    return CreditEligibilityResponse(
        dispute_id=dispute.id,
        dispute_reference=dispute.case_reference,
        dispute_amount=dispute.dispute_amount,
        currency=dispute.currency,
        reason_code=dispute.reason_code.code,
        eligibility_status="ELIGIBLE",
        configured_threshold=threshold,
        explanation="Dispute qualifies for provisional credit.",
    )


async def request_provisional_credit(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
    *,
    idempotency_key: str | None = None,
    request: Request | None = None,
) -> ProvisionalCreditResponse:
    elig = await evaluate_credit_eligibility(db, principal, dispute_id)
    if elig.existing_credit_id is not None:
        existing = await db.scalar(
            select(ProvisionalCredit).where(ProvisionalCredit.id == elig.existing_credit_id)
        )
        assert existing is not None
        return ProvisionalCreditResponse.model_validate(existing)

    if elig.eligibility_status != "ELIGIBLE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=elig.explanation,
        )

    dispute = await _load_dispute_for_credit(db, dispute_id)
    idem_key = idempotency_key or f"pc-req:{dispute.id}"
    existing_by_key = await db.scalar(
        select(ProvisionalCredit).where(ProvisionalCredit.idempotency_key == idem_key)
    )
    if existing_by_key is not None:
        return ProvisionalCreditResponse.model_validate(existing_by_key)

    now = datetime.now(timezone.utc)
    credit = ProvisionalCredit(
        dispute_id=dispute.id,
        reference_id=f"PC-{now.year}-{uuid.uuid4().hex[:8].upper()}",
        idempotency_key=idem_key,
        amount=dispute.dispute_amount,
        currency=dispute.currency,
        status=ProvisionalCreditStatus.REQUESTED,
        requested_at=now,
    )
    db.add(credit)
    await db.flush()

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.PROVISIONAL_CREDIT_REQUESTED,
            previous_status=dispute.status,
            new_status=dispute.status,
            description=f"Provisional credit {credit.reference_id} requested ({credit.currency} {credit.amount}).",
        )
    )
    await create_in_app_notification(
        db,
        recipient_id=dispute.cardholder.user_id,
        dispute_id=dispute.id,
        notification_type=NotificationType.PROVISIONAL_CREDIT_POSTED,
        message=f"Provisional credit request {credit.reference_id} has been initiated for {dispute.case_reference}.",
    )
    await record_audit_log(
        db,
        action="PROVISIONAL_CREDIT_REQUESTED",
        entity_type="ProvisionalCredit",
        entity_id=credit.id,
        actor_id=principal.user.id,
        after_data={"reference_id": credit.reference_id, "amount": str(credit.amount)},
        request=request,
    )
    await db.commit()
    await db.refresh(credit)
    return ProvisionalCreditResponse.model_validate(credit)


async def process_provisional_credit(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    credit_id: uuid.UUID,
    request: Request | None = None,
) -> ProvisionalCreditResponse:
    credit = await db.scalar(
        select(ProvisionalCredit)
        .options(
            selectinload(ProvisionalCredit.dispute).selectinload(DisputeCase.cardholder),
            selectinload(ProvisionalCredit.dispute)
            .selectinload(DisputeCase.transaction)
            .selectinload(Transaction.card),
        )
        .where(ProvisionalCredit.id == credit_id)
    )
    if credit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provisional credit not found.")

    if credit.status == ProvisionalCreditStatus.POSTED:
        return ProvisionalCreditResponse.model_validate(credit)
    if credit.status not in {ProvisionalCreditStatus.REQUESTED, ProvisionalCreditStatus.FAILED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot process credit in status {credit.status.value}.",
        )

    dispute_ref = credit.dispute.case_reference
    last_four = credit.dispute.transaction.card.last_four
    amount = credit.amount
    currency = credit.currency
    post_idem_key = f"cms-post:{credit.id}"

    # External adapter call executed OUTSIDE open row lock
    cms_resp = await card_management_adapter.post_provisional_credit(
        dispute_reference=dispute_ref,
        card_last_four=last_four,
        amount=amount,
        currency=currency,
        idempotency_key=post_idem_key,
    )

    locked = await db.scalar(
        select(ProvisionalCredit)
        .options(selectinload(ProvisionalCredit.dispute).selectinload(DisputeCase.cardholder))
        .where(ProvisionalCredit.id == credit_id)
        .with_for_update()
    )
    assert locked is not None
    if locked.status == ProvisionalCreditStatus.POSTED:
        await db.commit()
        return ProvisionalCreditResponse.model_validate(locked)

    now = datetime.now(timezone.utc)
    locked.attempt_count += 1

    if not cms_resp.success:
        locked.last_error = f"{cms_resp.error_code}: {cms_resp.error_message}"
        if not cms_resp.recoverable:
            locked.status = ProvisionalCreditStatus.FAILED
            locked.failed_at = now
        await record_audit_log(
            db,
            action="PROVISIONAL_CREDIT_FAILED",
            entity_type="ProvisionalCredit",
            entity_id=locked.id,
            actor_id=actor_id,
            after_data={"recoverable": cms_resp.recoverable, "error": locked.last_error},
            request=request,
        )
        await db.commit()
        await db.refresh(locked)
        if cms_resp.recoverable:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Recoverable CMS error: {cms_resp.error_message}",
            )
        return ProvisionalCreditResponse.model_validate(locked)

    locked.status = ProvisionalCreditStatus.POSTED
    locked.external_cms_ref = cms_resp.external_reference
    locked.posted_at = now
    locked.last_error = None

    ledger_idem = f"ledger-post:{locked.id}"
    existing_ledger = await db.scalar(
        select(CreditLedger).where(CreditLedger.idempotency_key == ledger_idem)
    )
    if existing_ledger is None:
        db.add(
            CreditLedger(
                dispute_id=locked.dispute_id,
                provisional_credit_id=locked.id,
                transaction_type=CreditLedgerEntryType.PROVISIONAL_CREDIT_ISSUE,
                amount=locked.amount,
                currency=locked.currency,
                direction="CREDIT",
                reference_id=f"LED-{now.year}-{uuid.uuid4().hex[:8].upper()}",
                processing_reference=cms_resp.external_reference,
                idempotency_key=ledger_idem,
                metadata_json={"cms_ref": cms_resp.external_reference},
            )
        )

    db.add(
        CaseAction(
            dispute_id=locked.dispute_id,
            actor_id=actor_id,
            action_type=CaseActionType.PROVISIONAL_CREDIT_POSTED,
            previous_status=locked.dispute.status,
            new_status=locked.dispute.status,
            description=f"Provisional credit {locked.reference_id} posted ({cms_resp.external_reference}).",
        )
    )
    await create_in_app_notification(
        db,
        recipient_id=locked.dispute.cardholder.user_id,
        dispute_id=locked.dispute_id,
        notification_type=NotificationType.PROVISIONAL_CREDIT_POSTED,
        message=f"Provisional credit of {locked.currency} {locked.amount} posted for {locked.dispute.case_reference}.",
    )
    await record_audit_log(
        db,
        action="PROVISIONAL_CREDIT_POSTED",
        entity_type="ProvisionalCredit",
        entity_id=locked.id,
        actor_id=actor_id,
        after_data={"external_cms_ref": cms_resp.external_reference},
        request=request,
    )
    await db.commit()
    await db.refresh(locked)
    return ProvisionalCreditResponse.model_validate(locked)


async def reverse_provisional_credit(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    credit_id: uuid.UUID,
    request: Request | None = None,
) -> ProvisionalCreditResponse:
    credit = await db.scalar(
        select(ProvisionalCredit)
        .options(selectinload(ProvisionalCredit.dispute).selectinload(DisputeCase.cardholder))
        .where(ProvisionalCredit.id == credit_id)
    )
    if credit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provisional credit not found.")

    if credit.status == ProvisionalCreditStatus.REVERSED:
        return ProvisionalCreditResponse.model_validate(credit)

    if credit.dispute.resolution_outcome != ResolutionOutcome.MERCHANT_WON:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provisional credit can only be reversed when resolution_outcome is MERCHANT_WON.",
        )

    if credit.status != ProvisionalCreditStatus.POSTED or not credit.external_cms_ref:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only POSTED provisional credits can be reversed (current: {credit.status.value}).",
        )

    rev_idem_key = f"cms-rev:{credit.id}"
    cms_resp = await card_management_adapter.reverse_provisional_credit(
        dispute_reference=credit.dispute.case_reference,
        original_cms_ref=credit.external_cms_ref,
        amount=credit.amount,
        currency=credit.currency,
        idempotency_key=rev_idem_key,
    )

    locked = await db.scalar(
        select(ProvisionalCredit)
        .options(selectinload(ProvisionalCredit.dispute).selectinload(DisputeCase.cardholder))
        .where(ProvisionalCredit.id == credit_id)
        .with_for_update()
    )
    assert locked is not None
    if locked.status == ProvisionalCreditStatus.REVERSED:
        await db.commit()
        return ProvisionalCreditResponse.model_validate(locked)

    now = datetime.now(timezone.utc)
    locked.attempt_count += 1

    if not cms_resp.success:
        locked.last_error = f"{cms_resp.error_code}: {cms_resp.error_message}"
        await record_audit_log(
            db,
            action="PROVISIONAL_CREDIT_REVERSAL_FAILED",
            entity_type="ProvisionalCredit",
            entity_id=locked.id,
            actor_id=actor_id,
            after_data={"recoverable": cms_resp.recoverable, "error": locked.last_error},
            request=request,
        )
        await db.commit()
        raise HTTPException(
            status_code=(
                status.HTTP_503_SERVICE_UNAVAILABLE
                if cms_resp.recoverable
                else status.HTTP_400_BAD_REQUEST
            ),
            detail=f"Credit reversal failed: {cms_resp.error_message}",
        )

    locked.status = ProvisionalCreditStatus.REVERSED
    locked.reversal_reference = cms_resp.external_reference
    locked.reversed_at = now
    locked.last_error = None

    ledger_idem = f"ledger-rev:{locked.id}"
    existing_ledger = await db.scalar(
        select(CreditLedger).where(CreditLedger.idempotency_key == ledger_idem)
    )
    if existing_ledger is None:
        db.add(
            CreditLedger(
                dispute_id=locked.dispute_id,
                provisional_credit_id=locked.id,
                transaction_type=CreditLedgerEntryType.PROVISIONAL_CREDIT_REVERSAL,
                amount=locked.amount,
                currency=locked.currency,
                direction="DEBIT",
                reference_id=f"LED-{now.year}-{uuid.uuid4().hex[:8].upper()}",
                processing_reference=cms_resp.external_reference,
                idempotency_key=ledger_idem,
                metadata_json={"original_cms_ref": locked.external_cms_ref},
            )
        )

    db.add(
        CaseAction(
            dispute_id=locked.dispute_id,
            actor_id=actor_id,
            action_type=CaseActionType.PROVISIONAL_CREDIT_REVERSED,
            previous_status=locked.dispute.status,
            new_status=locked.dispute.status,
            description=f"Provisional credit {locked.reference_id} reversed ({cms_resp.external_reference}).",
        )
    )
    await create_in_app_notification(
        db,
        recipient_id=locked.dispute.cardholder.user_id,
        dispute_id=locked.dispute_id,
        notification_type=NotificationType.DISPUTE_RESOLVED,
        message=f"Provisional credit {locked.reference_id} was reversed following merchant win on {locked.dispute.case_reference}.",
    )
    await record_audit_log(
        db,
        action="PROVISIONAL_CREDIT_REVERSED",
        entity_type="ProvisionalCredit",
        entity_id=locked.id,
        actor_id=actor_id,
        after_data={"reversal_reference": cms_resp.external_reference},
        request=request,
    )
    await db.commit()
    await db.refresh(locked)
    return ProvisionalCreditResponse.model_validate(locked)


async def get_credit_by_dispute(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
) -> ProvisionalCreditResponse | None:
    dispute = await _load_dispute_for_credit(db, dispute_id)
    _ensure_credit_read_access(principal, dispute)
    if not dispute.provisional_credits:
        return None
    return ProvisionalCreditResponse.model_validate(dispute.provisional_credits[0])


async def list_all_credits(db: AsyncSession) -> list[ProvisionalCreditResponse]:
    rows = (
        await db.scalars(select(ProvisionalCredit).order_by(ProvisionalCredit.created_at.desc()))
    ).all()
    return [ProvisionalCreditResponse.model_validate(r) for r in rows]


async def get_credit_history(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    credit_id: uuid.UUID,
) -> CreditHistoryResponse:
    credit = await db.scalar(
        select(ProvisionalCredit)
        .options(
            selectinload(ProvisionalCredit.dispute),
            selectinload(ProvisionalCredit.ledger_entries),
        )
        .where(ProvisionalCredit.id == credit_id)
    )
    if credit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provisional credit not found.")
    _ensure_credit_read_access(principal, credit.dispute)

    entries = sorted(credit.ledger_entries, key=lambda e: e.created_at)
    return CreditHistoryResponse(
        credit=ProvisionalCreditResponse.model_validate(credit),
        ledger_entries=[CreditLedgerEntryResponse.model_validate(e) for e in entries],
    )


async def run_financial_reconciliation(db: AsyncSession) -> FinancialReconciliationResponse:
    """Compare ProvisionalCredit records against append-only CreditLedger entries."""
    now = datetime.now(timezone.utc)
    credits = (
        await db.scalars(
            select(ProvisionalCredit).options(selectinload(ProvisionalCredit.ledger_entries))
        )
    ).all()
    all_ledgers = (await db.scalars(select(CreditLedger))).all()

    mismatches: list[ReconciliationMismatchItem] = []
    consistent = 0

    # Track duplicate external CMS references across provisional credits
    cms_ref_counts: dict[str, int] = {}
    for c in credits:
        if c.external_cms_ref:
            cms_ref_counts[c.external_cms_ref] = cms_ref_counts.get(c.external_cms_ref, 0) + 1

    # Track duplicate processing references across ledger entries of the same type
    ledger_ref_counts: dict[tuple[CreditLedgerEntryType, str], int] = {}
    for entry in all_ledgers:
        if entry.processing_reference:
            key = (entry.transaction_type, entry.processing_reference)
            ledger_ref_counts[key] = ledger_ref_counts.get(key, 0) + 1

    for credit in credits:
        entries = credit.ledger_entries
        issue_entries = [
            e for e in entries if e.transaction_type == CreditLedgerEntryType.PROVISIONAL_CREDIT_ISSUE
        ]
        rev_entries = [
            e for e in entries if e.transaction_type == CreditLedgerEntryType.PROVISIONAL_CREDIT_REVERSAL
        ]

        has_issue = False
        if credit.external_cms_ref and cms_ref_counts.get(credit.external_cms_ref, 0) > 1:
            has_issue = True
            mismatches.append(
                ReconciliationMismatchItem(
                    credit_id=credit.id,
                    dispute_id=credit.dispute_id,
                    issue_type="DUPLICATE_EXTERNAL_REFERENCE",
                    details=f"Duplicate external_cms_ref '{credit.external_cms_ref}' detected across credits.",
                )
            )
        if any(
            entry.processing_reference
            and ledger_ref_counts.get((entry.transaction_type, entry.processing_reference), 0) > 1
            for entry in entries
        ):
            has_issue = True
            mismatches.append(
                ReconciliationMismatchItem(
                    credit_id=credit.id,
                    dispute_id=credit.dispute_id,
                    issue_type="DUPLICATE_EXTERNAL_REFERENCE",
                    details=f"Duplicate ledger processing_reference detected for credit {credit.reference_id}.",
                )
            )
        if credit.status == ProvisionalCreditStatus.POSTED and len(issue_entries) != 1:
            has_issue = True
            mismatches.append(
                ReconciliationMismatchItem(
                    credit_id=credit.id,
                    dispute_id=credit.dispute_id,
                    issue_type="MISSING_POSTING_LEDGER",
                    details=f"POSTED credit {credit.reference_id} has {len(issue_entries)} issue ledger entries.",
                )
            )
        elif credit.status == ProvisionalCreditStatus.REVERSED and (
            len(issue_entries) != 1 or len(rev_entries) != 1
        ):
            has_issue = True
            mismatches.append(
                ReconciliationMismatchItem(
                    credit_id=credit.id,
                    dispute_id=credit.dispute_id,
                    issue_type="MISSING_REVERSAL_LEDGER",
                    details=(
                        f"REVERSED credit {credit.reference_id} has {len(issue_entries)} issue "
                        f"and {len(rev_entries)} reversal entries."
                    ),
                )
            )
        elif credit.status == ProvisionalCreditStatus.FAILED:
            has_issue = True
            mismatches.append(
                ReconciliationMismatchItem(
                    credit_id=credit.id,
                    dispute_id=credit.dispute_id,
                    issue_type="FAILED_CREDIT",
                    details=f"Credit {credit.reference_id} failed: {credit.last_error or 'unknown'}.",
                )
            )

        for entry in entries:
            if entry.amount != credit.amount:
                has_issue = True
                mismatches.append(
                    ReconciliationMismatchItem(
                        credit_id=credit.id,
                        dispute_id=credit.dispute_id,
                        issue_type="AMOUNT_MISMATCH",
                        details=f"Ledger {entry.reference_id} amount {entry.amount} != credit {credit.amount}.",
                    )
                )

        if not has_issue:
            consistent += 1

    return FinancialReconciliationResponse(
        checked_at=now,
        total_credits_checked=len(credits),
        total_ledger_entries_checked=len(all_ledgers),
        consistent_count=consistent,
        mismatch_count=len(mismatches),
        mismatches=mismatches,
    )
