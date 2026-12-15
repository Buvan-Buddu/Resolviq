import math
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.rbac import AuthenticatedPrincipal
from app.integrations.evidence_storage import evidence_storage
from app.models.card import Cardholder
from app.models.case_management import CaseAction, CaseNote, InformationRequest
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    OPEN_DISPUTE_STATUSES,
    CaseActionType,
    DisputeStatus,
    ReasonCodeType,
    RoleCode,
)
from app.models.evidence import Evidence
from app.models.transaction import Transaction
from app.models.user import Role, User, UserRole
from app.schemas.analyst import (
    AnalystCaseDetailResponse,
    AnalystCaseQueueItem,
    AnalystDashboardResponse,
    AnalystEvidenceItem,
    AnalystSummaryResponse,
    AnalystTimelineItem,
    CardholderInfoResponseCreate,
    CaseNoteResponse,
    CaseTransitionAction,
    CaseTransitionRequest,
    InformationRequestCreate,
    InformationRequestResponse,
    PaginatedAnalystQueueResponse,
)
from app.services.audit_service import record_audit_log
from app.services.sla_service import compute_sla_metadata

SUPERVISORY_ROLES = {RoleCode.DISPUTE_SUPERVISOR, RoleCode.ADMINISTRATOR}
ELIGIBLE_ANALYST_ROLES = {RoleCode.DISPUTE_ANALYST, RoleCode.DISPUTE_SUPERVISOR}


def _is_supervisor(principal: AuthenticatedPrincipal) -> bool:
    return bool(SUPERVISORY_ROLES.intersection(principal.roles))


def _ensure_case_access(principal: AuthenticatedPrincipal, dispute: DisputeCase) -> None:
    """Supervisors/Admins may access all cases; Analysts may access assigned or unassigned queue cases."""
    if _is_supervisor(principal):
        return
    if dispute.assigned_analyst_id is not None and dispute.assigned_analyst_id != principal.user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: case is assigned to another analyst.",
        )


def _to_queue_item(dispute: DisputeCase, now: datetime) -> AnalystCaseQueueItem:
    return AnalystCaseQueueItem(
        id=dispute.id,
        case_reference=dispute.case_reference,
        status=dispute.status,
        reason_code=dispute.reason_code.code,
        reason_display_name=dispute.reason_code.display_name,
        dispute_amount=dispute.dispute_amount,
        currency=dispute.currency,
        merchant_name=dispute.transaction.merchant_name,
        external_tx_ref=dispute.transaction.external_tx_ref,
        cardholder_name=dispute.cardholder.user.full_name,
        assigned_analyst_id=dispute.assigned_analyst_id,
        assigned_analyst_name=dispute.assigned_analyst.full_name if dispute.assigned_analyst else None,
        created_at=dispute.created_at,
        sla=compute_sla_metadata(dispute, now=now),
    )


async def get_analyst_dashboard(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    *,
    analyst_id: uuid.UUID | None = None,
) -> AnalystDashboardResponse:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    stmt = select(DisputeCase).options(
        selectinload(DisputeCase.reason_code).selectinload(ReasonCode.sla_config),
    )

    if analyst_id is not None:
        if not _is_supervisor(principal) and analyst_id != principal.user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot filter dashboard metrics by another analyst.",
            )
        stmt = stmt.where(DisputeCase.assigned_analyst_id == analyst_id)
    elif not _is_supervisor(principal):
        stmt = stmt.where(
            or_(
                DisputeCase.assigned_analyst_id == principal.user.id,
                DisputeCase.assigned_analyst_id.is_(None),
            )
        )

    cases = (await db.scalars(stmt)).all()
    open_cases = [c for c in cases if c.status in OPEN_DISPUTE_STATUSES]

    assigned_count = sum(1 for c in open_cases if c.assigned_analyst_id is not None)
    unassigned_count = sum(1 for c in open_cases if c.assigned_analyst_id is None)
    awaiting_info_count = sum(1 for c in open_cases if c.status == DisputeStatus.INFO_REQUESTED)

    at_risk_count = 0
    breached_count = 0
    total_age_hours = 0.0
    for c in open_cases:
        sla = compute_sla_metadata(c, now=now)
        if sla.sla_status == "AT_RISK":
            at_risk_count += 1
        elif sla.sla_status == "BREACHED":
            breached_count += 1
        created_utc = c.created_at if c.created_at.tzinfo else c.created_at.replace(tzinfo=timezone.utc)
        total_age_hours += max((now - created_utc).total_seconds() / 3600.0, 0.0)

    resolved_today = sum(
        1
        for c in cases
        if c.resolved_at is not None
        and (c.resolved_at if c.resolved_at.tzinfo else c.resolved_at.replace(tzinfo=timezone.utc))
        >= today_start
    )
    avg_age = round(total_age_hours / len(open_cases), 1) if open_cases else None

    return AnalystDashboardResponse(
        total_open_cases=len(open_cases),
        assigned_cases=assigned_count,
        unassigned_cases=unassigned_count,
        awaiting_information_cases=awaiting_info_count,
        nearing_sla_breach_cases=at_risk_count,
        breached_cases=breached_count,
        resolved_today_cases=resolved_today,
        average_case_age_hours=avg_age,
    )


async def list_analyst_cases(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    *,
    search: str | None = None,
    status_filter: DisputeStatus | None = None,
    reason_code: ReasonCodeType | None = None,
    assignment: str | None = None,
    sla_status: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    sort_by: str = "sla_remaining",
    sort_order: str = "asc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedAnalystQueueResponse:
    now = datetime.now(timezone.utc)
    stmt = (
        select(DisputeCase)
        .join(Transaction, DisputeCase.transaction_id == Transaction.id)
        .join(ReasonCode, DisputeCase.reason_code_id == ReasonCode.id)
        .options(
            selectinload(DisputeCase.transaction),
            selectinload(DisputeCase.reason_code).selectinload(ReasonCode.sla_config),
            selectinload(DisputeCase.cardholder).selectinload(Cardholder.user),
            selectinload(DisputeCase.assigned_analyst),
        )
    )

    if not _is_supervisor(principal):
        stmt = stmt.where(
            or_(
                DisputeCase.assigned_analyst_id == principal.user.id,
                DisputeCase.assigned_analyst_id.is_(None),
            )
        )

    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                DisputeCase.case_reference.ilike(term),
                Transaction.merchant_name.ilike(term),
                Transaction.external_tx_ref.ilike(term),
            )
        )

    if status_filter is not None:
        stmt = stmt.where(DisputeCase.status == status_filter)
    else:
        # Default queue excludes CLOSED cases unless explicitly filtered
        stmt = stmt.where(DisputeCase.status != DisputeStatus.CLOSED)

    if reason_code is not None:
        stmt = stmt.where(ReasonCode.code == reason_code)

    if assignment == "unassigned":
        stmt = stmt.where(DisputeCase.assigned_analyst_id.is_(None))
    elif assignment == "mine":
        stmt = stmt.where(DisputeCase.assigned_analyst_id == principal.user.id)
    elif assignment == "assigned":
        stmt = stmt.where(DisputeCase.assigned_analyst_id.is_not(None))

    if created_from is not None:
        stmt = stmt.where(DisputeCase.created_at >= created_from)
    if created_to is not None:
        stmt = stmt.where(DisputeCase.created_at <= created_to)

    # Server-side sorting
    if sort_by == "oldest":
        stmt = stmt.order_by(asc(DisputeCase.created_at))
    elif sort_by == "amount":
        order_fn = asc if sort_order.lower() == "asc" else desc
        stmt = stmt.order_by(order_fn(DisputeCase.dispute_amount))
    else:
        # Default: prioritize least SLA time remaining (earliest sla_due_at first)
        stmt = stmt.order_by(DisputeCase.sla_due_at.asc().nulls_last(), DisputeCase.created_at.asc())

    all_rows = (await db.scalars(stmt)).all()
    queue_items = [_to_queue_item(row, now) for row in all_rows]

    if sla_status:
        target_sla = sla_status.strip().upper()
        queue_items = [item for item in queue_items if item.sla.sla_status == target_sla]

    total = len(queue_items)
    total_pages = max(math.ceil(total / page_size), 1) if total > 0 else 1
    start = (page - 1) * page_size
    paged_items = queue_items[start : start + page_size]

    return PaginatedAnalystQueueResponse(
        items=paged_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


async def list_unassigned_cases(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
) -> list[AnalystCaseQueueItem]:
    res = await list_analyst_cases(
        db,
        principal,
        assignment="unassigned",
        page=1,
        page_size=100,
    )
    return res.items


async def get_team_workload(db: AsyncSession) -> list[AnalystSummaryResponse]:
    now = datetime.now(timezone.utc)
    users = (
        await db.scalars(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .options(selectinload(User.user_roles).selectinload(UserRole.role))
            .where(User.is_active.is_(True), Role.code.in_(ELIGIBLE_ANALYST_ROLES))
            .distinct()
        )
    ).all()

    open_cases = (
        await db.scalars(
            select(DisputeCase)
            .options(selectinload(DisputeCase.reason_code).selectinload(ReasonCode.sla_config))
            .where(
                DisputeCase.status.in_(OPEN_DISPUTE_STATUSES),
                DisputeCase.assigned_analyst_id.is_not(None),
            )
        )
    ).all()

    active_counts: dict[uuid.UUID, int] = {}
    breached_counts: dict[uuid.UUID, int] = {}
    for c in open_cases:
        if c.assigned_analyst_id is None:
            continue
        active_counts[c.assigned_analyst_id] = active_counts.get(c.assigned_analyst_id, 0) + 1
        if compute_sla_metadata(c, now=now).sla_status == "BREACHED":
            breached_counts[c.assigned_analyst_id] = breached_counts.get(c.assigned_analyst_id, 0) + 1

    return [
        AnalystSummaryResponse(
            id=u.id,
            full_name=u.full_name,
            email=u.email,
            roles=[ur.role.code.value for ur in u.user_roles if ur.role],
            active_cases_count=active_counts.get(u.id, 0),
            breached_cases_count=breached_counts.get(u.id, 0),
        )
        for u in users
    ]


async def _validate_target_analyst(db: AsyncSession, analyst_id: uuid.UUID) -> User:
    target = await db.scalar(
        select(User)
        .options(selectinload(User.user_roles).selectinload(UserRole.role))
        .where(User.id == analyst_id)
    )
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target analyst not found.")
    if not target.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign case to an inactive user.",
        )
    target_roles = {ur.role.code for ur in target.user_roles if ur.role and ur.role.is_active}
    if not ELIGIBLE_ANALYST_ROLES.intersection(target_roles):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target user does not hold an eligible analyst or supervisor role.",
        )
    return target


async def assign_case(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
    analyst_id: uuid.UUID,
    *,
    reason: str | None = None,
    is_reassignment: bool = False,
    request: Request | None = None,
) -> AnalystCaseDetailResponse:
    if is_reassignment and not _is_supervisor(principal):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only supervisors or administrators may reassign cases.",
        )

    if not _is_supervisor(principal) and analyst_id != principal.user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Analysts may only assign unassigned cases to themselves.",
        )

    target_analyst = await _validate_target_analyst(db, analyst_id)

    # Row-level lock for safe concurrent assignment
    dispute = await db.scalar(
        select(DisputeCase).where(DisputeCase.id == case_id).with_for_update()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    if dispute.status == DisputeStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Closed disputes cannot be assigned or modified.",
        )

    if not is_reassignment and dispute.assigned_analyst_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Case is already assigned. Use supervisor reassignment instead.",
        )

    previous_analyst_id = dispute.assigned_analyst_id
    now = datetime.now(timezone.utc)
    dispute.assigned_analyst_id = target_analyst.id
    dispute.assigned_by_id = principal.user.id
    dispute.assigned_at = now

    action_label = "reassigned" if is_reassignment else "assigned"
    desc = f"Case {action_label} to {target_analyst.full_name}"
    if reason:
        desc += f" ({reason.strip()})"

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.ASSIGNED,
            previous_status=dispute.status,
            new_status=dispute.status,
            description=desc,
        )
    )

    await record_audit_log(
        db,
        action="CASE_REASSIGNED" if is_reassignment else "CASE_ASSIGNED",
        entity_type="DisputeCase",
        entity_id=dispute.id,
        actor_id=principal.user.id,
        before_data={"assigned_analyst_id": str(previous_analyst_id) if previous_analyst_id else None},
        after_data={
            "assigned_analyst_id": str(target_analyst.id),
            "assigned_by_id": str(principal.user.id),
            "reason": reason,
        },
        request=request,
    )
    await db.commit()
    return await get_analyst_case_detail(db, principal, dispute.id)


async def _load_full_dispute_for_analyst(db: AsyncSession, case_id: uuid.UUID) -> DisputeCase:
    stmt = (
        select(DisputeCase)
        .options(
            selectinload(DisputeCase.transaction).selectinload(Transaction.card),
            selectinload(DisputeCase.reason_code).selectinload(ReasonCode.sla_config),
            selectinload(DisputeCase.cardholder).selectinload(Cardholder.user),
            selectinload(DisputeCase.assigned_analyst),
            selectinload(DisputeCase.evidences),
            selectinload(DisputeCase.notes).selectinload(CaseNote.author),
            selectinload(DisputeCase.actions).selectinload(CaseAction.actor),
        )
        .where(DisputeCase.id == case_id)
    )
    dispute = await db.scalar(stmt)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    return dispute


async def get_analyst_case_detail(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
) -> AnalystCaseDetailResponse:
    dispute = await _load_full_dispute_for_analyst(db, case_id)
    _ensure_case_access(principal, dispute)

    info_reqs = (
        await db.scalars(
            select(InformationRequest)
            .options(selectinload(InformationRequest.requested_by))
            .where(InformationRequest.dispute_id == dispute.id)
            .order_by(InformationRequest.requested_at.asc())
        )
    ).all()

    notes = sorted(dispute.notes, key=lambda n: n.created_at)
    actions = sorted(dispute.actions, key=lambda a: a.created_at)
    evidences = sorted(dispute.evidences, key=lambda e: e.uploaded_at)

    return AnalystCaseDetailResponse(
        id=dispute.id,
        case_reference=dispute.case_reference,
        status=dispute.status,
        resolution_outcome=dispute.resolution_outcome,
        reason_code=dispute.reason_code.code,
        reason_display_name=dispute.reason_code.display_name,
        dispute_amount=dispute.dispute_amount,
        currency=dispute.currency,
        description=dispute.description,
        reason_details=dispute.reason_details,
        created_at=dispute.created_at,
        updated_at=dispute.updated_at,
        assigned_analyst_id=dispute.assigned_analyst_id,
        assigned_analyst_name=dispute.assigned_analyst.full_name if dispute.assigned_analyst else None,
        assigned_at=dispute.assigned_at,
        sla=compute_sla_metadata(dispute),
        cardholder_id=dispute.cardholder.id,
        cardholder_name=dispute.cardholder.user.full_name,
        cardholder_email=dispute.cardholder.user.email,
        cardholder_customer_ref=dispute.cardholder.customer_ref,
        transaction_id=dispute.transaction.id,
        external_tx_ref=dispute.transaction.external_tx_ref,
        merchant_name=dispute.transaction.merchant_name,
        transaction_amount=dispute.transaction.amount,
        transaction_currency=dispute.transaction.currency,
        transaction_date=dispute.transaction.transaction_date,
        posting_date=dispute.transaction.posting_date,
        masked_pan=dispute.transaction.card.masked_pan,
        card_last_four=dispute.transaction.card.last_four,
        evidences=[AnalystEvidenceItem.model_validate(e, from_attributes=True) for e in evidences],
        internal_notes=[
            CaseNoteResponse(
                id=n.id,
                dispute_id=n.dispute_id,
                author_id=n.author_id,
                author_name=n.author.full_name,
                content=n.content,
                is_internal=n.is_internal,
                created_at=n.created_at,
            )
            for n in notes
        ],
        information_requests=[
            InformationRequestResponse(
                id=ir.id,
                dispute_id=ir.dispute_id,
                requested_by_id=ir.requested_by_id,
                requested_by_name=ir.requested_by.full_name if ir.requested_by else None,
                requested_items=ir.requested_items,
                request_message=ir.request_message,
                requested_at=ir.requested_at,
                status=ir.status,
                response_message=ir.response_message,
                responded_at=ir.responded_at,
            )
            for ir in info_reqs
        ],
        timeline=[
            AnalystTimelineItem(
                id=a.id,
                action_type=a.action_type,
                actor_id=a.actor_id,
                actor_name=a.actor.full_name if a.actor else "System",
                previous_status=a.previous_status,
                new_status=a.new_status,
                description=a.description,
                created_at=a.created_at,
            )
            for a in actions
        ],
    )


async def add_internal_note(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
    content: str,
    request: Request | None = None,
) -> CaseNoteResponse:
    dispute = await db.scalar(select(DisputeCase).where(DisputeCase.id == case_id))
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    _ensure_case_access(principal, dispute)

    if dispute.status == DisputeStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add notes to a closed dispute.",
        )

    note = CaseNote(
        dispute_id=dispute.id,
        author_id=principal.user.id,
        content=content.strip(),
        is_internal=True,
    )
    db.add(note)
    await db.flush()

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.NOTE_ADDED,
            previous_status=dispute.status,
            new_status=dispute.status,
            description="Internal analyst note added.",
        )
    )
    await record_audit_log(
        db,
        action="INTERNAL_NOTE_ADDED",
        entity_type="CaseNote",
        entity_id=note.id,
        actor_id=principal.user.id,
        after_data={"dispute_id": str(dispute.id)},
        request=request,
    )
    await db.commit()
    await db.refresh(note)

    return CaseNoteResponse(
        id=note.id,
        dispute_id=note.dispute_id,
        author_id=note.author_id,
        author_name=principal.user.full_name,
        content=note.content,
        is_internal=note.is_internal,
        created_at=note.created_at,
    )


async def list_internal_notes(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
) -> list[CaseNoteResponse]:
    dispute = await db.scalar(select(DisputeCase).where(DisputeCase.id == case_id))
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    _ensure_case_access(principal, dispute)

    notes = (
        await db.scalars(
            select(CaseNote)
            .options(selectinload(CaseNote.author))
            .where(CaseNote.dispute_id == dispute.id)
            .order_by(CaseNote.created_at.asc())
        )
    ).all()
    return [
        CaseNoteResponse(
            id=n.id,
            dispute_id=n.dispute_id,
            author_id=n.author_id,
            author_name=n.author.full_name,
            content=n.content,
            is_internal=n.is_internal,
            created_at=n.created_at,
        )
        for n in notes
    ]


_TRANSITION_RULES: dict[CaseTransitionAction, tuple[set[DisputeStatus], DisputeStatus]] = {
    CaseTransitionAction.START_INVESTIGATION: (
        {DisputeStatus.SUBMITTED},
        DisputeStatus.UNDER_REVIEW,
    ),
    CaseTransitionAction.RESUME_INVESTIGATION: (
        {DisputeStatus.INFO_REQUESTED},
        DisputeStatus.UNDER_REVIEW,
    ),
    CaseTransitionAction.PREPARE_CHARGEBACK: (
        {DisputeStatus.UNDER_REVIEW},
        DisputeStatus.CHARGEBACK_RAISED,
    ),
    CaseTransitionAction.RECORD_OUTCOME: (
        {
            DisputeStatus.UNDER_REVIEW,
            DisputeStatus.CHARGEBACK_RAISED,
            DisputeStatus.MERCHANT_RESPONDED,
            DisputeStatus.PRE_ARBITRATION,
        },
        DisputeStatus.RESOLVED,
    ),
    CaseTransitionAction.CLOSE_CASE: (
        {DisputeStatus.RESOLVED},
        DisputeStatus.CLOSED,
    ),
}


async def transition_case(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
    payload: CaseTransitionRequest,
    request: Request | None = None,
) -> AnalystCaseDetailResponse:
    dispute = await db.scalar(
        select(DisputeCase).where(DisputeCase.id == case_id).with_for_update()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    _ensure_case_access(principal, dispute)

    if dispute.status == DisputeStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Closed disputes cannot be transitioned or edited.",
        )

    allowed_from, target_status = _TRANSITION_RULES[payload.action]
    if dispute.status not in allowed_from:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot perform {payload.action.value} from status {dispute.status.value}.",
        )

    if payload.action == CaseTransitionAction.RECORD_OUTCOME and payload.resolution_outcome is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="resolution_outcome is required when recording an investigation outcome.",
        )

    prev_status = dispute.status
    now = datetime.now(timezone.utc)
    dispute.status = target_status

    if payload.action == CaseTransitionAction.RECORD_OUTCOME:
        dispute.resolution_outcome = payload.resolution_outcome
        dispute.resolved_at = now
    elif payload.action == CaseTransitionAction.CLOSE_CASE:
        dispute.closed_at = now

    action_type = (
        CaseActionType.CLOSED
        if target_status == DisputeStatus.CLOSED
        else CaseActionType.STATUS_CHANGED
    )
    desc_map = {
        CaseTransitionAction.START_INVESTIGATION: "Investigation started by analyst.",
        CaseTransitionAction.RESUME_INVESTIGATION: "Investigation resumed.",
        CaseTransitionAction.PREPARE_CHARGEBACK: (
            "Case marked ready for chargeback processing (internal preparation; network submission simulated in Phase 5)."
        ),
        CaseTransitionAction.RECORD_OUTCOME: (
            f"Investigation outcome recorded: {payload.resolution_outcome.value if payload.resolution_outcome else ''}."
        ),
        CaseTransitionAction.CLOSE_CASE: "Dispute case closed.",
    }
    description = desc_map[payload.action]
    if payload.notes:
        description += f" Notes: {payload.notes.strip()}"

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=action_type,
            previous_status=prev_status,
            new_status=target_status,
            description=description,
        )
    )

    await record_audit_log(
        db,
        action=f"CASE_{payload.action.value}",
        entity_type="DisputeCase",
        entity_id=dispute.id,
        actor_id=principal.user.id,
        before_data={"status": prev_status.value},
        after_data={
            "status": target_status.value,
            "resolution_outcome": (
                payload.resolution_outcome.value if payload.resolution_outcome else None
            ),
        },
        request=request,
    )
    await db.commit()
    return await get_analyst_case_detail(db, principal, dispute.id)


async def request_additional_information(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
    payload: InformationRequestCreate,
    request: Request | None = None,
) -> InformationRequestResponse:
    dispute = await db.scalar(
        select(DisputeCase).where(DisputeCase.id == case_id).with_for_update()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    _ensure_case_access(principal, dispute)

    if dispute.status not in {DisputeStatus.SUBMITTED, DisputeStatus.UNDER_REVIEW}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot request information when status is {dispute.status.value}.",
        )

    prev_status = dispute.status
    now = datetime.now(timezone.utc)
    dispute.status = DisputeStatus.INFO_REQUESTED

    info_req = InformationRequest(
        dispute_id=dispute.id,
        requested_by_id=principal.user.id,
        requested_items=[item.strip() for item in payload.requested_items if item.strip()],
        request_message=payload.request_message.strip(),
        requested_at=now,
        status="PENDING",
    )
    db.add(info_req)
    await db.flush()

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.STATUS_CHANGED,
            previous_status=prev_status,
            new_status=DisputeStatus.INFO_REQUESTED,
            description=f"Additional information requested: {payload.request_message.strip()}",
        )
    )
    await record_audit_log(
        db,
        action="INFORMATION_REQUESTED",
        entity_type="InformationRequest",
        entity_id=info_req.id,
        actor_id=principal.user.id,
        before_data={"status": prev_status.value},
        after_data={"status": DisputeStatus.INFO_REQUESTED.value, "items": info_req.requested_items},
        request=request,
    )
    await db.commit()
    await db.refresh(info_req)

    return InformationRequestResponse(
        id=info_req.id,
        dispute_id=info_req.dispute_id,
        requested_by_id=info_req.requested_by_id,
        requested_by_name=principal.user.full_name,
        requested_items=info_req.requested_items,
        request_message=info_req.request_message,
        requested_at=info_req.requested_at,
        status=info_req.status,
        response_message=info_req.response_message,
        responded_at=info_req.responded_at,
    )


async def list_cardholder_information_requests(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
) -> list[InformationRequestResponse]:
    if principal.user.cardholder_profile is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cardholder profile required.")

    dispute = await db.scalar(select(DisputeCase).where(DisputeCase.id == case_id))
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    if dispute.cardholder_id != principal.user.cardholder_profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    rows = (
        await db.scalars(
            select(InformationRequest)
            .where(InformationRequest.dispute_id == dispute.id)
            .order_by(InformationRequest.requested_at.asc())
        )
    ).all()

    return [
        InformationRequestResponse(
            id=ir.id,
            dispute_id=ir.dispute_id,
            requested_by_id=ir.requested_by_id,
            requested_by_name=None,
            requested_items=ir.requested_items,
            request_message=ir.request_message,
            requested_at=ir.requested_at,
            status=ir.status,
            response_message=ir.response_message,
            responded_at=ir.responded_at,
        )
        for ir in rows
    ]


async def submit_cardholder_information_response(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
    payload: CardholderInfoResponseCreate,
    request: Request | None = None,
) -> InformationRequestResponse:
    if principal.user.cardholder_profile is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cardholder profile required.")

    dispute = await db.scalar(
        select(DisputeCase).where(DisputeCase.id == case_id).with_for_update()
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    if dispute.cardholder_id != principal.user.cardholder_profile.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if dispute.status != DisputeStatus.INFO_REQUESTED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Case is not currently awaiting cardholder information.",
        )

    pending_req = await db.scalar(
        select(InformationRequest)
        .where(
            InformationRequest.dispute_id == dispute.id,
            InformationRequest.status == "PENDING",
        )
        .order_by(InformationRequest.requested_at.desc())
    )
    if pending_req is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pending information request found for this dispute.",
        )

    now = datetime.now(timezone.utc)
    pending_req.status = "RESPONDED"
    pending_req.response_message = payload.response_message.strip()
    pending_req.responded_by_id = principal.user.id
    pending_req.responded_at = now

    dispute.status = DisputeStatus.UNDER_REVIEW

    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=principal.user.id,
            action_type=CaseActionType.STATUS_CHANGED,
            previous_status=DisputeStatus.INFO_REQUESTED,
            new_status=DisputeStatus.UNDER_REVIEW,
            description="Cardholder submitted requested information; investigation resumed.",
        )
    )
    await record_audit_log(
        db,
        action="CARDHOLDER_INFO_RESPONDED",
        entity_type="InformationRequest",
        entity_id=pending_req.id,
        actor_id=principal.user.id,
        before_data={"status": DisputeStatus.INFO_REQUESTED.value},
        after_data={"status": DisputeStatus.UNDER_REVIEW.value},
        request=request,
    )
    await db.commit()
    await db.refresh(pending_req)

    return InformationRequestResponse(
        id=pending_req.id,
        dispute_id=pending_req.dispute_id,
        requested_by_id=pending_req.requested_by_id,
        requested_by_name=None,
        requested_items=pending_req.requested_items,
        request_message=pending_req.request_message,
        requested_at=pending_req.requested_at,
        status=pending_req.status,
        response_message=pending_req.response_message,
        responded_at=pending_req.responded_at,
    )


async def download_analyst_evidence(
    db: AsyncSession,
    principal: AuthenticatedPrincipal,
    case_id: uuid.UUID,
    evidence_id: uuid.UUID,
) -> tuple[Evidence, bytes]:
    dispute = await db.scalar(select(DisputeCase).where(DisputeCase.id == case_id))
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    _ensure_case_access(principal, dispute)

    evidence = await db.scalar(
        select(Evidence).where(Evidence.id == evidence_id, Evidence.dispute_id == dispute.id)
    )
    if evidence is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")

    content = await evidence_storage.read_file(evidence.storage_reference)
    return evidence, content
