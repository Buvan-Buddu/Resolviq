import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.rbac import AuthenticatedPrincipal
from app.integrations.card_network import NetworkScenario, card_network_adapter
from app.models.case_management import CaseAction
from app.models.dispute import DisputeCase
from app.models.enums import (
    CaseActionType,
    DisputeStatus,
    MerchantResponseType,
    NetworkSubmissionStatus,
    NetworkSubmissionType,
    NotificationType,
    ResolutionOutcome,
)
from app.models.network import MerchantResponse, NetworkSubmission
from app.schemas.network import (
    MerchantResponseItem,
    MerchantResponseReviewRequest,
    NetworkSubmissionResponse,
)
from app.services.audit_service import record_audit_log
from app.services.eligibility_service import validate_required_evidence_items
from app.services.notification_service import create_in_app_notification


async def submit_chargeback(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
    *,
    idempotency_key: str | None = None,
    request: Request | None = None,
) -> NetworkSubmissionResponse:
    dispute = await db.scalar(
        select(DisputeCase)
        .options(
            selectinload(DisputeCase.reason_code),
            selectinload(DisputeCase.evidences),
            selectinload(DisputeCase.cardholder),
            selectinload(DisputeCase.network_submissions),
        )
        .where(DisputeCase.id == dispute_id)
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")

    if dispute.status in {DisputeStatus.RESOLVED, DisputeStatus.CLOSED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot submit chargeback when dispute status is {dispute.status.value}.",
        )

    existing_ack = next(
        (
            s
            for s in dispute.network_submissions
            if s.submission_type == NetworkSubmissionType.INITIAL_CHARGEBACK
            and s.submission_status
            in {NetworkSubmissionStatus.ACKNOWLEDGED, NetworkSubmissionStatus.ACCEPTED}
        ),
        None,
    )
    if existing_ack is not None:
        return NetworkSubmissionResponse.model_validate(existing_ack)

    idem_key = idempotency_key or f"cb-init:{dispute.id}"
    existing_by_key = await db.scalar(
        select(NetworkSubmission).where(NetworkSubmission.idempotency_key == idem_key)
    )
    if (
        existing_by_key is not None
        and existing_by_key.submission_status == NetworkSubmissionStatus.ACKNOWLEDGED
    ):
        return NetworkSubmissionResponse.model_validate(existing_by_key)

    if dispute.status not in {
        DisputeStatus.SUBMITTED,
        DisputeStatus.UNDER_REVIEW,
        DisputeStatus.CHARGEBACK_RAISED,
    }:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Dispute status {dispute.status.value} is not eligible for chargeback submission.",
        )

    validate_required_evidence_items(
        dispute.reason_code,
        [e.evidence_type or "" for e in dispute.evidences],
    )

    net_result = await card_network_adapter.submit_chargeback(
        dispute_reference=dispute.case_reference,
        reason_code=dispute.reason_code.code.value,
        amount=dispute.dispute_amount,
        currency=dispute.currency,
        idempotency_key=idem_key,
    )

    now = datetime.now(timezone.utc)
    if existing_by_key is None:
        submission = NetworkSubmission(
            dispute_id=dispute.id,
            submission_type=NetworkSubmissionType.INITIAL_CHARGEBACK,
            network_reference=net_result.network_reference or f"NET-FAIL-{uuid.uuid4().hex[:8].upper()}",
            idempotency_key=idem_key,
            submission_status=NetworkSubmissionStatus.PENDING,
            request_payload={
                "dispute_reference": dispute.case_reference,
                "reason_code": dispute.reason_code.code.value,
                "amount": str(dispute.dispute_amount),
                "currency": dispute.currency,
            },
            attempt_count=1,
            submitted_at=now,
        )
        db.add(submission)
        await db.flush()
    else:
        submission = existing_by_key
        submission.attempt_count += 1

    if not net_result.acknowledged:
        submission.last_error = f"{net_result.error_code}: {net_result.error_message}"
        submission.response_payload = net_result.response_payload
        if not net_result.recoverable:
            submission.submission_status = NetworkSubmissionStatus.REJECTED

        await record_audit_log(
            db,
            action="CHARGEBACK_SUBMISSION_FAILED",
            entity_type="NetworkSubmission",
            entity_id=submission.id,
            actor_id=principal.user.id,
            after_data={"recoverable": net_result.recoverable, "error": submission.last_error},
            request=request,
        )
        await db.commit()
        if net_result.recoverable:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Recoverable network error: {net_result.error_message}",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Network rejected chargeback: {net_result.error_message}",
        )

    assert net_result.network_reference is not None
    submission.network_reference = net_result.network_reference
    submission.submission_status = NetworkSubmissionStatus.ACKNOWLEDGED
    submission.acknowledged_at = now
    submission.response_payload = net_result.response_payload
    submission.last_error = None

    prev_status = dispute.status
    dispute.status = DisputeStatus.CHARGEBACK_RAISED

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.NETWORK_SUBMITTED,
            previous_status=prev_status,
            new_status=DisputeStatus.CHARGEBACK_RAISED,
            description=f"Chargeback submitted and acknowledged ({submission.network_reference}).",
        )
    )
    await create_in_app_notification(
        db,
        recipient_id=dispute.cardholder.user_id,
        dispute_id=dispute.id,
        notification_type=NotificationType.DISPUTE_SUBMITTED,
        message=f"Chargeback {submission.network_reference} acknowledged for {dispute.case_reference}.",
    )
    await record_audit_log(
        db,
        action="CHARGEBACK_SUBMITTED",
        entity_type="NetworkSubmission",
        entity_id=submission.id,
        actor_id=principal.user.id,
        after_data={"network_reference": submission.network_reference},
        request=request,
    )
    await db.commit()
    await db.refresh(submission)
    return NetworkSubmissionResponse.model_validate(submission)


async def list_network_submissions(
    db: AsyncSession,
    *,
    dispute_id: uuid.UUID | None = None,
) -> list[NetworkSubmissionResponse]:
    stmt = select(NetworkSubmission).order_by(NetworkSubmission.submitted_at.desc())
    if dispute_id is not None:
        stmt = stmt.where(NetworkSubmission.dispute_id == dispute_id)
    rows = (await db.scalars(stmt)).all()
    return [NetworkSubmissionResponse.model_validate(r) for r in rows]


async def get_network_submission(
    db: AsyncSession,
    submission_id: uuid.UUID,
) -> NetworkSubmissionResponse:
    row = await db.scalar(
        select(NetworkSubmission).where(NetworkSubmission.id == submission_id)
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Network submission not found.")
    return NetworkSubmissionResponse.model_validate(row)


async def record_simulated_merchant_response(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    dispute_id: uuid.UUID,
    scenario: NetworkScenario | None = None,
    request: Request | None = None,
) -> MerchantResponseItem:
    dispute = await db.scalar(
        select(DisputeCase)
        .options(
            selectinload(DisputeCase.network_submissions),
            selectinload(DisputeCase.cardholder),
        )
        .where(DisputeCase.id == dispute_id)
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")

    ack_sub = next(
        (
            s
            for s in dispute.network_submissions
            if s.submission_status == NetworkSubmissionStatus.ACKNOWLEDGED
        ),
        None,
    )
    if ack_sub is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No acknowledged chargeback submission found for this dispute.",
        )

    sim = await card_network_adapter.fetch_merchant_response(
        network_reference=ack_sub.network_reference,
        scenario=scenario,
    )
    assert sim is not None

    now = datetime.now(timezone.utc)
    resp_type = MerchantResponseType(sim.response_type)
    mr = MerchantResponse(
        dispute_id=dispute.id,
        network_submission_id=ack_sub.id,
        response_type=resp_type,
        merchant_evidence_ref=sim.merchant_evidence_ref,
        description=sim.description,
        received_at=now,
    )
    db.add(mr)
    await db.flush()

    prev_status = dispute.status
    if resp_type == MerchantResponseType.ACCEPT_LIABILITY:
        dispute.status = DisputeStatus.RESOLVED
        dispute.resolution_outcome = ResolutionOutcome.CARDHOLDER_WON
        dispute.resolved_at = now
    elif resp_type == MerchantResponseType.NO_RESPONSE:
        dispute.status = DisputeStatus.RESOLVED
        dispute.resolution_outcome = ResolutionOutcome.CARDHOLDER_WON
        dispute.resolved_at = now
    else:
        dispute.status = DisputeStatus.MERCHANT_RESPONDED

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=actor_id,
            action_type=CaseActionType.MERCHANT_RESPONSE_RECEIVED,
            previous_status=prev_status,
            new_status=dispute.status,
            description=f"Merchant response received: {resp_type.value}.",
        )
    )
    await create_in_app_notification(
        db,
        recipient_id=dispute.cardholder.user_id,
        dispute_id=dispute.id,
        notification_type=NotificationType.DISPUTE_RESOLVED
        if dispute.status == DisputeStatus.RESOLVED
        else NotificationType.INFO_REQUESTED,
        message=f"Merchant response ({resp_type.value}) recorded for {dispute.case_reference}.",
    )
    await record_audit_log(
        db,
        action="MERCHANT_RESPONSE_RECEIVED",
        entity_type="MerchantResponse",
        entity_id=mr.id,
        actor_id=actor_id,
        after_data={"response_type": resp_type.value, "dispute_status": dispute.status.value},
        request=request,
    )
    await db.commit()
    await db.refresh(mr)
    return MerchantResponseItem.model_validate(mr)


async def list_merchant_responses(
    db: AsyncSession,
    *,
    dispute_id: uuid.UUID | None = None,
) -> list[MerchantResponseItem]:
    stmt = select(MerchantResponse).order_by(MerchantResponse.received_at.desc())
    if dispute_id is not None:
        stmt = stmt.where(MerchantResponse.dispute_id == dispute_id)
    rows = (await db.scalars(stmt)).all()
    return [MerchantResponseItem.model_validate(r) for r in rows]


async def get_merchant_response(
    db: AsyncSession,
    response_id: uuid.UUID,
) -> MerchantResponseItem:
    row = await db.scalar(select(MerchantResponse).where(MerchantResponse.id == response_id))
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Merchant response not found.")
    return MerchantResponseItem.model_validate(row)


async def review_merchant_response(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    response_id: uuid.UUID,
    payload: MerchantResponseReviewRequest,
    request: Request | None = None,
) -> MerchantResponseItem:
    mr = await db.scalar(
        select(MerchantResponse)
        .options(selectinload(MerchantResponse.dispute))
        .where(MerchantResponse.id == response_id)
    )
    if mr is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Merchant response not found.")

    now = datetime.now(timezone.utc)
    mr.reviewed_by_id = principal.user.id
    mr.reviewed_at = now
    mr.review_decision = payload.decision
    mr.review_notes = payload.notes.strip()

    dispute = mr.dispute
    prev_status = dispute.status
    if payload.decision == "ACCEPT_MERCHANT":
        dispute.status = DisputeStatus.RESOLVED
        dispute.resolution_outcome = ResolutionOutcome.MERCHANT_WON
        dispute.resolved_at = now

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.STATUS_CHANGED,
            previous_status=prev_status,
            new_status=dispute.status,
            description=f"Analyst reviewed merchant response: {payload.decision}.",
        )
    )
    await record_audit_log(
        db,
        action="MERCHANT_RESPONSE_REVIEWED",
        entity_type="MerchantResponse",
        entity_id=mr.id,
        actor_id=principal.user.id,
        after_data={"decision": payload.decision, "dispute_status": dispute.status.value},
        request=request,
    )
    await db.commit()
    await db.refresh(mr)
    return MerchantResponseItem.model_validate(mr)


async def submit_pre_arbitration(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    dispute_id: uuid.UUID,
    *,
    justification: str,
    idempotency_key: str | None = None,
    request: Request | None = None,
) -> NetworkSubmissionResponse:
    dispute = await db.scalar(
        select(DisputeCase)
        .options(
            selectinload(DisputeCase.evidences),
            selectinload(DisputeCase.merchant_responses),
            selectinload(DisputeCase.network_submissions),
        )
        .where(DisputeCase.id == dispute_id)
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")

    if dispute.status != DisputeStatus.MERCHANT_RESPONDED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pre-arbitration requires dispute status MERCHANT_RESPONDED.",
        )

    rep_response = next(
        (
            mr
            for mr in dispute.merchant_responses
            if mr.response_type == MerchantResponseType.REPRESENTMENT
        ),
        None,
    )
    if rep_response is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pre-arbitration requires an eligible merchant REPRESENTMENT response.",
        )

    if len(dispute.evidences) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Relevant supporting evidence is required before pre-arbitration.",
        )

    orig_cb = next(
        (
            s
            for s in dispute.network_submissions
            if s.submission_type == NetworkSubmissionType.INITIAL_CHARGEBACK
            and s.submission_status == NetworkSubmissionStatus.ACKNOWLEDGED
        ),
        None,
    )
    if orig_cb is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Original acknowledged chargeback submission not found.",
        )

    idem_key = idempotency_key or f"pre-arb:{dispute.id}"
    net_res = await card_network_adapter.submit_pre_arbitration(
        dispute_reference=dispute.case_reference,
        original_network_ref=orig_cb.network_reference,
        justification=justification.strip(),
        idempotency_key=idem_key,
    )
    if not net_res.acknowledged or not net_res.network_reference:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=net_res.error_message or "Pre-arbitration rejected by simulated network.",
        )

    now = datetime.now(timezone.utc)
    submission = NetworkSubmission(
        dispute_id=dispute.id,
        submission_type=NetworkSubmissionType.PRE_ARBITRATION,
        network_reference=net_res.network_reference,
        idempotency_key=idem_key,
        submission_status=NetworkSubmissionStatus.ACCEPTED,
        justification=justification.strip(),
        request_payload={"original_network_ref": orig_cb.network_reference},
        response_payload=net_res.response_payload,
        attempt_count=1,
        submitted_at=now,
        acknowledged_at=now,
    )
    db.add(submission)
    await db.flush()

    prev_status = dispute.status
    dispute.status = DisputeStatus.PRE_ARBITRATION

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.NETWORK_SUBMITTED,
            previous_status=prev_status,
            new_status=DisputeStatus.PRE_ARBITRATION,
            description=f"Pre-arbitration submitted ({submission.network_reference}).",
        )
    )
    await record_audit_log(
        db,
        action="PRE_ARBITRATION_SUBMITTED",
        entity_type="NetworkSubmission",
        entity_id=submission.id,
        actor_id=principal.user.id,
        after_data={"network_reference": submission.network_reference, "response": net_res.response_payload},
        request=request,
    )
    await db.commit()
    await db.refresh(submission)
    return NetworkSubmissionResponse.model_validate(submission)


async def list_pre_arbitration_submissions(
    db: AsyncSession,
    dispute_id: uuid.UUID,
) -> list[NetworkSubmissionResponse]:
    rows = (
        await db.scalars(
            select(NetworkSubmission)
            .where(
                NetworkSubmission.dispute_id == dispute_id,
                NetworkSubmission.submission_type == NetworkSubmissionType.PRE_ARBITRATION,
            )
            .order_by(NetworkSubmission.submitted_at.desc())
        )
    ).all()
    return [NetworkSubmissionResponse.model_validate(r) for r in rows]
