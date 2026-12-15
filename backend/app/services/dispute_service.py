import base64
import binascii
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.rbac import AuthenticatedPrincipal
from app.integrations.evidence_storage import evidence_storage, validate_evidence_file
from app.models.case_management import CaseAction
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    OPEN_DISPUTE_STATUSES,
    CaseActionType,
    DisputeStatus,
    SLAEventType,
)
from app.models.evidence import Evidence
from app.models.sla import SLAEvent
from app.models.transaction import Transaction
from app.schemas.portal import (
    DisputeActionTimelineItem,
    DisputeDetailResponse,
    DisputeListItemResponse,
    DisputeSubmitRequest,
    EvidenceMetadataResponse,
)
from app.services.audit_service import record_audit_log
from app.services.cardholder_service import _require_cardholder_profile
from app.services.eligibility_service import (
    evaluate_transaction_eligibility,
    validate_reason_specific_details,
    validate_required_evidence_items,
)


def _generate_case_reference(now: datetime) -> str:
    return f"DSP-{now.year}-{uuid.uuid4().hex[:8].upper()}"


async def create_dispute_case(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    payload: DisputeSubmitRequest,
    request: Request | None = None,
) -> DisputeDetailResponse:
    """Create a dispute case with full ownership, 120-day eligibility, evidence, SLA, and concurrency safety."""
    cardholder = _require_cardholder_profile(principal)

    tx = await db.scalar(
        select(Transaction)
        .options(selectinload(Transaction.card))
        .where(Transaction.id == payload.transaction_id)
    )
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found.")
    if tx.card.cardholder_id != cardholder.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: transaction belongs to another cardholder.",
        )

    existing_open = await db.scalar(
        select(DisputeCase).where(
            DisputeCase.transaction_id == tx.id,
            DisputeCase.status.in_(OPEN_DISPUTE_STATUSES),
        )
    )
    elig = evaluate_transaction_eligibility(tx, existing_open)
    if not elig.eligible:
        if elig.existing_case_reference:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": elig.reason,
                    "existing_case_reference": elig.existing_case_reference,
                },
            )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=elig.reason)

    if payload.dispute_amount > tx.amount:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Dispute amount cannot exceed the original transaction amount.",
        )

    reason_code = await db.scalar(
        select(ReasonCode)
        .options(selectinload(ReasonCode.sla_config))
        .where(ReasonCode.id == payload.reason_code_id, ReasonCode.is_active.is_(True))
    )
    if reason_code is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active reason code not found.",
        )

    validate_reason_specific_details(reason_code, payload.reason_details)
    validate_required_evidence_items(
        reason_code,
        [item.evidence_type for item in payload.initial_evidence],
    )

    decoded_files: list[tuple[str, str, str, bytes]] = []
    for item in payload.initial_evidence:
        try:
            raw_bytes = base64.b64decode(item.content_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid base64 payload for evidence '{item.file_name}'.",
            )
        safe_name, normalized_ct = validate_evidence_file(
            filename=item.file_name,
            content_type=item.content_type,
            content=raw_bytes,
        )
        decoded_files.append((item.evidence_type.strip().upper(), safe_name, normalized_ct, raw_bytes))

    now = datetime.now(timezone.utc)
    sla_hours = (
        reason_code.sla_config.sla_duration_hours
        if reason_code.sla_config and reason_code.sla_config.is_active
        else reason_code.default_sla_days * 24
    )
    sla_due_at = now + timedelta(hours=sla_hours)

    dispute_id = uuid.uuid4()
    dispute = DisputeCase(
        id=dispute_id,
        case_reference=_generate_case_reference(now),
        cardholder_id=cardholder.id,
        transaction_id=tx.id,
        reason_code_id=reason_code.id,
        dispute_amount=payload.dispute_amount,
        currency=tx.currency,
        description=payload.description.strip(),
        reason_details=payload.reason_details,
        status=DisputeStatus.SUBMITTED,
        sla_started_at=now,
        sla_due_at=sla_due_at,
    )
    db.add(dispute)

    saved_refs: list[str] = []
    try:
        await db.flush()

        for ev_type, safe_name, normalized_ct, raw_bytes in decoded_files:
            storage_ref = await evidence_storage.save_file(
                dispute_id=dispute.id,
                filename=safe_name,
                content=raw_bytes,
            )
            saved_refs.append(storage_ref)
            db.add(
                Evidence(
                    dispute_id=dispute.id,
                    uploaded_by_id=principal.user.id,
                    file_name=safe_name,
                    storage_reference=storage_ref,
                    file_type=normalized_ct,
                    evidence_type=ev_type,
                    file_size_bytes=len(raw_bytes),
                    uploaded_at=now,
                )
            )

        db.add(
            CaseAction(
                dispute_id=dispute.id,
                actor_id=principal.user.id,
                action_type=CaseActionType.CREATED,
                previous_status=None,
                new_status=DisputeStatus.SUBMITTED,
                description=f"Dispute {dispute.case_reference} submitted by cardholder.",
            )
        )

        if reason_code.sla_config:
            db.add(
                SLAEvent(
                    dispute_id=dispute.id,
                    sla_config_id=reason_code.sla_config.id,
                    event_type=SLAEventType.STARTED,
                    event_at=now,
                    notes=f"SLA started ({sla_hours} hours).",
                )
            )

        await record_audit_log(
            db,
            action="DISPUTE_SUBMITTED",
            entity_type="DisputeCase",
            entity_id=dispute.id,
            actor_id=principal.user.id,
            after_data={
                "case_reference": dispute.case_reference,
                "transaction_id": str(tx.id),
                "reason_code": reason_code.code.value,
                "dispute_amount": str(dispute.dispute_amount),
                "evidence_count": len(decoded_files),
            },
            request=request,
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        for ref in saved_refs:
            await evidence_storage.delete_file(ref)

        concurrent_open = await db.scalar(
            select(DisputeCase).where(
                DisputeCase.transaction_id == tx.id,
                DisputeCase.cardholder_id == cardholder.id,
                DisputeCase.status.in_(OPEN_DISPUTE_STATUSES),
            )
        )
        ref_code = concurrent_open.case_reference if concurrent_open else None
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "An open dispute already exists for this transaction.",
                "existing_case_reference": ref_code,
            },
        )
    except Exception:
        await db.rollback()
        for ref in saved_refs:
            await evidence_storage.delete_file(ref)
        raise

    return await get_cardholder_dispute_detail(db, principal, dispute.id)


async def list_cardholder_disputes(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
) -> list[DisputeListItemResponse]:
    cardholder = _require_cardholder_profile(principal)
    stmt = (
        select(DisputeCase)
        .options(
            selectinload(DisputeCase.transaction),
            selectinload(DisputeCase.reason_code),
        )
        .where(DisputeCase.cardholder_id == cardholder.id)
        .order_by(DisputeCase.created_at.desc())
    )
    rows = (await db.scalars(stmt)).all()
    return [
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
        for d in rows
    ]


async def get_cardholder_dispute_owned(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
) -> DisputeCase:
    cardholder = _require_cardholder_profile(principal)
    stmt = (
        select(DisputeCase)
        .options(
            selectinload(DisputeCase.transaction).selectinload(Transaction.card),
            selectinload(DisputeCase.reason_code),
            selectinload(DisputeCase.evidences),
            selectinload(DisputeCase.actions),
        )
        .where(DisputeCase.id == dispute_id)
    )
    dispute = await db.scalar(stmt)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found.")
    if dispute.cardholder_id != cardholder.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: dispute belongs to another cardholder.",
        )
    return dispute


async def get_cardholder_dispute_detail(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
) -> DisputeDetailResponse:
    dispute = await get_cardholder_dispute_owned(db, principal, dispute_id)
    sorted_actions = sorted(dispute.actions, key=lambda a: a.created_at)
    sorted_evidences = sorted(dispute.evidences, key=lambda e: e.uploaded_at)

    # Note: Internal analyst CaseNotes are intentionally never returned to cardholders.
    return DisputeDetailResponse(
        id=dispute.id,
        case_reference=dispute.case_reference,
        cardholder_id=dispute.cardholder_id,
        transaction_id=dispute.transaction_id,
        merchant_name=dispute.transaction.merchant_name,
        transaction_amount=dispute.transaction.amount,
        transaction_date=dispute.transaction.transaction_date,
        posting_date=dispute.transaction.posting_date,
        card_last_four=dispute.transaction.card.last_four,
        reason_code_id=dispute.reason_code_id,
        reason_code=dispute.reason_code.code,
        reason_display_name=dispute.reason_code.display_name,
        provisional_credit_eligible=dispute.reason_code.provisional_credit_eligible,
        dispute_amount=dispute.dispute_amount,
        currency=dispute.currency,
        description=dispute.description,
        reason_details=dispute.reason_details,
        status=dispute.status,
        resolution_outcome=dispute.resolution_outcome,
        sla_started_at=dispute.sla_started_at,
        sla_due_at=dispute.sla_due_at,
        resolved_at=dispute.resolved_at,
        closed_at=dispute.closed_at,
        created_at=dispute.created_at,
        updated_at=dispute.updated_at,
        evidences=[EvidenceMetadataResponse.model_validate(e) for e in sorted_evidences],
        timeline=[DisputeActionTimelineItem.model_validate(a) for a in sorted_actions],
    )


async def get_dispute_timeline(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
) -> list[DisputeActionTimelineItem]:
    dispute = await get_cardholder_dispute_owned(db, principal, dispute_id)
    sorted_actions = sorted(dispute.actions, key=lambda a: a.created_at)
    return [DisputeActionTimelineItem.model_validate(a) for a in sorted_actions]
