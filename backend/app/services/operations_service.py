import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.rbac import AuthenticatedPrincipal
from app.models.approval import ApprovalRequest
from app.models.card import Cardholder
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    OPEN_DISPUTE_STATUSES,
    ApprovalStatus,
    CreditLedgerEntryType,
    DisputeStatus,
    ProvisionalCreditStatus,
    ReasonCodeType,
    SLAEventType,
)
from app.models.financial import CreditLedger, ProvisionalCredit
from app.models.sla import SLAEvent
from app.schemas.operations import (
    EscalationEventItem,
    OperationsDashboardResponse,
    ReasonCodeCountItem,
    StatusCountItem,
    SupervisorOverviewResponse,
    TeamPerformanceSummary,
)
from app.services.analyst_service import _to_queue_item, get_team_workload
from app.services.approval_service import list_approval_requests
from app.services.sla_service import compute_sla_metadata


async def list_sla_escalations(db: AsyncSession) -> list[EscalationEventItem]:
    rows = (
        await db.scalars(
            select(SLAEvent)
            .options(selectinload(SLAEvent.dispute).selectinload(DisputeCase.transaction))
            .where(
                SLAEvent.event_type.in_(
                    [SLAEventType.WARNING_THRESHOLD_REACHED, SLAEventType.BREACHED]
                )
            )
            .order_by(SLAEvent.event_at.desc())
            .limit(100)
        )
    ).all()
    return [
        EscalationEventItem(
            id=ev.id,
            dispute_id=ev.dispute_id,
            case_reference=ev.dispute.case_reference,
            merchant_name=ev.dispute.transaction.merchant_name,
            event_type=ev.event_type,
            event_at=ev.event_at,
            notes=ev.notes,
        )
        for ev in rows
    ]


async def get_supervisor_overview(
    db: AsyncSession,
    _principal: AuthenticatedPrincipal,
) -> SupervisorOverviewResponse:
    now = datetime.now(timezone.utc)
    all_approvals = await list_approval_requests(db)
    pending_approvals = [a for a in all_approvals if a.status == ApprovalStatus.PENDING]
    approval_history = [a for a in all_approvals if a.status != ApprovalStatus.PENDING][:20]

    cases = (
        await db.scalars(
            select(DisputeCase)
            .options(
                selectinload(DisputeCase.transaction),
                selectinload(DisputeCase.reason_code).selectinload(ReasonCode.sla_config),
                selectinload(DisputeCase.cardholder).selectinload(Cardholder.user),
                selectinload(DisputeCase.assigned_analyst),
            )
            .order_by(DisputeCase.sla_due_at.asc().nulls_last())
        )
    ).all()

    open_cases = [c for c in cases if c.status in OPEN_DISPUTE_STATUSES]
    at_risk_items = []
    breached_items = []
    for c in open_cases:
        item = _to_queue_item(c, now)
        if item.sla.sla_status == "AT_RISK":
            at_risk_items.append(item)
        elif item.sla.sla_status == "BREACHED":
            breached_items.append(item)

    total_resolved = sum(1 for c in cases if c.status == DisputeStatus.RESOLVED)
    total_closed = sum(1 for c in cases if c.status == DisputeStatus.CLOSED)
    breach_rate = (
        round((len(breached_items) / len(open_cases)) * 100.0, 1) if open_cases else 0.0
    )

    workload = await get_team_workload(db)
    escalations = await list_sla_escalations(db)

    return SupervisorOverviewResponse(
        pending_approvals_count=len(pending_approvals),
        at_risk_count=len(at_risk_items),
        breached_count=len(breached_items),
        pending_approvals=pending_approvals,
        approval_history=approval_history,
        at_risk_cases=at_risk_items,
        breached_cases=breached_items,
        team_workload=workload,
        escalations=escalations,
        performance=TeamPerformanceSummary(
            total_resolved=total_resolved,
            total_closed=total_closed,
            sla_breach_rate_percent=breach_rate,
        ),
    )


async def get_operations_dashboard(
    db: AsyncSession,
    *,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    status_filter: DisputeStatus | None = None,
    reason_code: ReasonCodeType | None = None,
    analyst_id: uuid.UUID | None = None,
) -> OperationsDashboardResponse:
    now = datetime.now(timezone.utc)
    stmt = (
        select(DisputeCase)
        .join(ReasonCode, DisputeCase.reason_code_id == ReasonCode.id)
        .options(
            selectinload(DisputeCase.reason_code).selectinload(ReasonCode.sla_config),
        )
    )
    if date_from is not None:
        stmt = stmt.where(DisputeCase.created_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(DisputeCase.created_at <= date_to)
    if status_filter is not None:
        stmt = stmt.where(DisputeCase.status == status_filter)
    if reason_code is not None:
        stmt = stmt.where(ReasonCode.code == reason_code)
    if analyst_id is not None:
        stmt = stmt.where(DisputeCase.assigned_analyst_id == analyst_id)

    disputes = (await db.scalars(stmt)).all()
    dispute_ids = [d.id for d in disputes]

    open_disputes = [d for d in disputes if d.status in OPEN_DISPUTE_STATUSES]
    closed_disputes = [d for d in disputes if d.status == DisputeStatus.CLOSED]

    at_risk = 0
    breached = 0
    for d in open_disputes:
        sla = compute_sla_metadata(d, now=now)
        if sla.sla_status == "AT_RISK":
            at_risk += 1
        elif sla.sla_status == "BREACHED":
            breached += 1

    resolved_durations: list[float] = []
    for d in disputes:
        if d.resolved_at is not None:
            created_utc = d.created_at if d.created_at.tzinfo else d.created_at.replace(tzinfo=timezone.utc)
            resolved_utc = d.resolved_at if d.resolved_at.tzinfo else d.resolved_at.replace(tzinfo=timezone.utc)
            resolved_durations.append(max((resolved_utc - created_utc).total_seconds() / 3600.0, 0.0))

    avg_res_hours = (
        round(sum(resolved_durations) / len(resolved_durations), 1)
        if resolved_durations
        else None
    )

    status_counts: dict[str, int] = {}
    reason_counts: dict[str, tuple[str, int]] = {}
    for d in disputes:
        status_counts[d.status.value] = status_counts.get(d.status.value, 0) + 1
        rc = d.reason_code.code.value
        prev_name, prev_cnt = reason_counts.get(rc, (d.reason_code.display_name, 0))
        reason_counts[rc] = (prev_name, prev_cnt + 1)

    pending_approvals = len(
        (
            await db.scalars(
                select(ApprovalRequest.id).where(ApprovalRequest.status == ApprovalStatus.PENDING)
            )
        ).all()
    )

    write_off_total = Decimal("0.00")
    provisional_credit_total = Decimal("0.00")
    if dispute_ids:
        wo_rows = (
            await db.scalars(
                select(CreditLedger.amount).where(
                    CreditLedger.dispute_id.in_(dispute_ids),
                    CreditLedger.transaction_type == CreditLedgerEntryType.WRITE_OFF,
                )
            )
        ).all()
        write_off_total = sum(wo_rows, Decimal("0.00"))

        pc_rows = (
            await db.scalars(
                select(ProvisionalCredit.amount).where(
                    ProvisionalCredit.dispute_id.in_(dispute_ids),
                    ProvisionalCredit.status == ProvisionalCreditStatus.POSTED,
                )
            )
        ).all()
        provisional_credit_total = sum(pc_rows, Decimal("0.00"))

    workload = await get_team_workload(db)

    return OperationsDashboardResponse(
        total_disputes=len(disputes),
        open_disputes=len(open_disputes),
        closed_disputes=len(closed_disputes),
        pending_approvals=pending_approvals,
        at_risk_cases=at_risk,
        breached_cases=breached,
        average_resolution_hours=avg_res_hours,
        disputes_by_status=[
            StatusCountItem(status=k, count=v) for k, v in sorted(status_counts.items())
        ],
        disputes_by_reason_code=[
            ReasonCodeCountItem(reason_code=k, display_name=v[0], count=v[1])
            for k, v in sorted(reason_counts.items())
        ],
        analyst_workload=workload,
        write_off_total=write_off_total,
        provisional_credit_total=provisional_credit_total,
    )
