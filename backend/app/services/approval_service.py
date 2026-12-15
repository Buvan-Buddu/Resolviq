import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.rbac import AuthenticatedPrincipal
from app.models.approval import ApprovalRequest
from app.models.case_management import CaseAction
from app.models.dispute import DisputeCase
from app.models.enums import (
    ApprovalStatus,
    ApprovalType,
    CaseActionType,
    CreditLedgerEntryType,
    DisputeStatus,
    NotificationType,
    ResolutionOutcome,
)
from app.models.financial import CreditLedger
from app.schemas.approval import (
    ApprovalRequestResponse,
    WriteOffApprovalCreateRequest,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_in_app_notification


def _to_approval_response(req: ApprovalRequest) -> ApprovalRequestResponse:
    return ApprovalRequestResponse(
        id=req.id,
        approval_reference=req.approval_reference,
        dispute_id=req.dispute_id,
        case_reference=req.dispute.case_reference if req.dispute else None,
        requested_by_id=req.requested_by_id,
        requested_by_name=req.requested_by.full_name if req.requested_by else None,
        assigned_supervisor_id=req.assigned_supervisor_id,
        approved_by_id=req.approved_by_id,
        approved_by_name=req.approved_by.full_name if req.approved_by else None,
        approval_type=req.approval_type,
        requested_amount=req.requested_amount,
        currency=req.currency,
        status=req.status,
        reason=req.reason,
        decision_notes=req.decision_notes,
        decided_at=req.decided_at,
        audit_reference=req.audit_reference,
        write_off_processed_at=req.write_off_processed_at,
        write_off_ledger_id=req.write_off_ledger_id,
        write_off_error=req.write_off_error,
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


async def _load_approval_with_relations(
    db: AsyncSession,
    approval_id: uuid.UUID,
) -> ApprovalRequest:
    req = await db.scalar(
        select(ApprovalRequest)
        .options(
            selectinload(ApprovalRequest.dispute).selectinload(DisputeCase.cardholder),
            selectinload(ApprovalRequest.requested_by),
            selectinload(ApprovalRequest.approved_by),
        )
        .where(ApprovalRequest.id == approval_id)
    )
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")
    return req


async def create_write_off_approval_request(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    payload: WriteOffApprovalCreateRequest,
    request: Request | None = None,
) -> ApprovalRequestResponse:
    dispute = await db.scalar(
        select(DisputeCase)
        .options(selectinload(DisputeCase.cardholder))
        .where(DisputeCase.id == payload.dispute_id)
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    if dispute.status == DisputeStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot request write-off approval for a closed dispute.",
        )
    if payload.requested_amount > dispute.dispute_amount:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Write-off amount cannot exceed the dispute amount.",
        )

    existing_pending = await db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.dispute_id == dispute.id,
            ApprovalRequest.approval_type == ApprovalType.WRITE_OFF,
            ApprovalRequest.status == ApprovalStatus.PENDING,
        )
    )
    if existing_pending is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A pending write-off approval ({existing_pending.approval_reference}) already exists.",
        )

    now = datetime.now(timezone.utc)
    approval = ApprovalRequest(
        approval_reference=f"APR-{now.year}-{uuid.uuid4().hex[:8].upper()}",
        dispute_id=dispute.id,
        requested_by_id=principal.user.id,
        assigned_supervisor_id=payload.assigned_supervisor_id,
        approval_type=ApprovalType.WRITE_OFF,
        requested_amount=payload.requested_amount,
        currency=dispute.currency,
        status=ApprovalStatus.PENDING,
        reason=payload.reason.strip(),
    )
    db.add(approval)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending write-off approval already exists for this dispute.",
        )

    audit = await record_audit_log(
        db,
        action="APPROVAL_REQUEST_CREATED",
        entity_type="ApprovalRequest",
        entity_id=approval.id,
        actor_id=principal.user.id,
        after_data={
            "approval_reference": approval.approval_reference,
            "dispute_id": str(dispute.id),
            "requested_amount": str(approval.requested_amount),
        },
        request=request,
    )
    approval.audit_reference = audit.id

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.APPROVAL_REQUESTED,
            previous_status=dispute.status,
            new_status=dispute.status,
            description=(
                f"Write-off approval {approval.approval_reference} requested "
                f"({approval.currency} {approval.requested_amount})."
            ),
        )
    )
    if payload.assigned_supervisor_id:
        await create_in_app_notification(
            db,
            recipient_id=payload.assigned_supervisor_id,
            dispute_id=dispute.id,
            notification_type=NotificationType.APPROVAL_REQUIRED,
            message=f"Approval required for {approval.approval_reference} ({dispute.case_reference}).",
        )

    await db.commit()
    loaded = await _load_approval_with_relations(db, approval.id)
    return _to_approval_response(loaded)


async def list_approval_requests(
    db: AsyncSession,
    *,
    status_filter: ApprovalStatus | None = None,
) -> list[ApprovalRequestResponse]:
    stmt = (
        select(ApprovalRequest)
        .options(
            selectinload(ApprovalRequest.dispute),
            selectinload(ApprovalRequest.requested_by),
            selectinload(ApprovalRequest.approved_by),
        )
        .order_by(ApprovalRequest.created_at.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(ApprovalRequest.status == status_filter)
    rows = (await db.scalars(stmt)).all()
    return [_to_approval_response(r) for r in rows]


async def get_approval_request_detail(
    db: AsyncSession,
    approval_id: uuid.UUID,
) -> ApprovalRequestResponse:
    req = await _load_approval_with_relations(db, approval_id)
    return _to_approval_response(req)


async def decide_approval_request(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    approval_id: uuid.UUID,
    *,
    approve: bool,
    decision_notes: str,
    request: Request | None = None,
) -> ApprovalRequestResponse:
    locked = await db.scalar(
        select(ApprovalRequest)
        .options(selectinload(ApprovalRequest.dispute).selectinload(DisputeCase.cardholder))
        .where(ApprovalRequest.id == approval_id)
        .with_for_update()
    )
    if locked is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")

    if locked.requested_by_id == principal.user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Analysts or supervisors cannot approve or reject their own approval requests.",
        )

    if locked.status != ApprovalStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request already decided with status {locked.status.value}.",
        )

    now = datetime.now(timezone.utc)
    new_status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
    locked.status = new_status
    locked.approved_by_id = principal.user.id
    locked.decision_notes = decision_notes.strip()
    locked.decided_at = now

    audit = await record_audit_log(
        db,
        action=f"APPROVAL_REQUEST_{new_status.value}",
        entity_type="ApprovalRequest",
        entity_id=locked.id,
        actor_id=principal.user.id,
        before_data={"status": ApprovalStatus.PENDING.value},
        after_data={"status": new_status.value, "decision_notes": locked.decision_notes},
        request=request,
    )
    locked.audit_reference = audit.id

    db.add(
        CaseAction(
            dispute_id=locked.dispute_id,
            actor_id=principal.user.id,
            action_type=CaseActionType.APPROVAL_DECIDED,
            previous_status=locked.dispute.status,
            new_status=locked.dispute.status,
            description=f"Approval {locked.approval_reference} {new_status.value}: {locked.decision_notes}",
        )
    )
    await create_in_app_notification(
        db,
        recipient_id=locked.requested_by_id,
        dispute_id=locked.dispute_id,
        notification_type=NotificationType.APPROVAL_REQUIRED,
        message=f"Your approval request {locked.approval_reference} was {new_status.value}.",
    )
    await db.commit()
    loaded = await _load_approval_with_relations(db, locked.id)
    return _to_approval_response(loaded)


async def process_approved_write_off(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    approval_id: uuid.UUID,
    request: Request | None = None,
) -> ApprovalRequestResponse:
    """Process an APPROVED write-off request exactly once with ledger & dispute outcome update."""
    locked = await db.scalar(
        select(ApprovalRequest)
        .options(selectinload(ApprovalRequest.dispute).selectinload(DisputeCase.cardholder))
        .where(ApprovalRequest.id == approval_id)
        .with_for_update()
    )
    if locked is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")

    if locked.write_off_processed_at is not None and locked.write_off_ledger_id is not None:
        await db.commit()
        loaded = await _load_approval_with_relations(db, locked.id)
        return _to_approval_response(loaded)

    if locked.status != ApprovalStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only APPROVED write-off requests can be processed (current: {locked.status.value}).",
        )

    now = datetime.now(timezone.utc)
    ledger_idem = f"write-off:{locked.id}"
    existing_ledger = await db.scalar(
        select(CreditLedger).where(CreditLedger.idempotency_key == ledger_idem)
    )

    if existing_ledger is None:
        ledger_entry = CreditLedger(
            dispute_id=locked.dispute_id,
            provisional_credit_id=None,
            transaction_type=CreditLedgerEntryType.WRITE_OFF,
            amount=locked.requested_amount,
            currency=locked.currency,
            direction="DEBIT",
            reference_id=f"WO-{now.year}-{uuid.uuid4().hex[:8].upper()}",
            processing_reference=locked.approval_reference,
            idempotency_key=ledger_idem,
            metadata_json={
                "approval_id": str(locked.id),
                "approved_by_id": str(locked.approved_by_id),
            },
        )
        db.add(ledger_entry)
        await db.flush()
    else:
        ledger_entry = existing_ledger

    locked.write_off_processed_at = now
    locked.write_off_ledger_id = ledger_entry.id
    locked.write_off_error = None

    dispute = locked.dispute
    prev_status = dispute.status
    if dispute.status != DisputeStatus.CLOSED:
        dispute.status = DisputeStatus.RESOLVED
    dispute.resolution_outcome = ResolutionOutcome.WRITTEN_OFF
    dispute.resolved_at = dispute.resolved_at or now

    audit = await record_audit_log(
        db,
        action="WRITE_OFF_PROCESSED",
        entity_type="ApprovalRequest",
        entity_id=locked.id,
        actor_id=principal.user.id,
        after_data={
            "ledger_reference": ledger_entry.reference_id,
            "amount": str(locked.requested_amount),
            "resolution_outcome": ResolutionOutcome.WRITTEN_OFF.value,
        },
        request=request,
    )
    locked.audit_reference = audit.id

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.STATUS_CHANGED,
            previous_status=prev_status,
            new_status=dispute.status,
            description=(
                f"Write-off processed via {locked.approval_reference} "
                f"(ledger {ledger_entry.reference_id}, {locked.currency} {locked.requested_amount})."
            ),
        )
    )
    await create_in_app_notification(
        db,
        recipient_id=dispute.cardholder.user_id,
        dispute_id=dispute.id,
        notification_type=NotificationType.DISPUTE_RESOLVED,
        message=f"Dispute {dispute.case_reference} resolved via write-off.",
    )
    await db.commit()
    loaded = await _load_approval_with_relations(db, locked.id)
    return _to_approval_response(loaded)


async def execute_below_threshold_write_off(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    *,
    dispute_id: uuid.UUID,
    amount: Decimal,
    reason: str,
    request: Request | None = None,
) -> CreditLedger:
    """Allow direct write-off only when amount <= WRITE_OFF_APPROVAL_THRESHOLD."""
    if amount > settings.WRITE_OFF_APPROVAL_THRESHOLD:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Write-off amount {amount} exceeds threshold {settings.WRITE_OFF_APPROVAL_THRESHOLD}; "
                "supervisor approval is required."
            ),
        )

    dispute = await db.scalar(
        select(DisputeCase)
        .options(selectinload(DisputeCase.cardholder))
        .where(DisputeCase.id == dispute_id)
        .with_for_update()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    if dispute.status == DisputeStatus.CLOSED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Closed disputes cannot be written off.")
    if amount > dispute.dispute_amount:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Write-off amount cannot exceed dispute amount.",
        )

    ledger_idem = f"direct-write-off:{dispute.id}"
    existing = await db.scalar(select(CreditLedger).where(CreditLedger.idempotency_key == ledger_idem))
    if existing is not None:
        return existing

    now = datetime.now(timezone.utc)
    ledger = CreditLedger(
        dispute_id=dispute.id,
        provisional_credit_id=None,
        transaction_type=CreditLedgerEntryType.WRITE_OFF,
        amount=amount,
        currency=dispute.currency,
        direction="DEBIT",
        reference_id=f"WO-{now.year}-{uuid.uuid4().hex[:8].upper()}",
        processing_reference=dispute.case_reference,
        idempotency_key=ledger_idem,
        metadata_json={"reason": reason.strip(), "direct_below_threshold": True},
    )
    db.add(ledger)
    await db.flush()

    prev_status = dispute.status
    dispute.status = DisputeStatus.RESOLVED
    dispute.resolution_outcome = ResolutionOutcome.WRITTEN_OFF
    dispute.resolved_at = now

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.STATUS_CHANGED,
            previous_status=prev_status,
            new_status=DisputeStatus.RESOLVED,
            description=f"Below-threshold write-off executed ({ledger.reference_id}).",
        )
    )
    await record_audit_log(
        db,
        action="DIRECT_WRITE_OFF_PROCESSED",
        entity_type="CreditLedger",
        entity_id=ledger.id,
        actor_id=principal.user.id,
        after_data={"amount": str(amount), "dispute_id": str(dispute.id)},
        request=request,
    )
    await db.commit()
    await db.refresh(ledger)
    return ledger
