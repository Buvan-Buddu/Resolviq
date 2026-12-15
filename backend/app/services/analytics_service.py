from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approval import ApprovalRequest
from app.models.audit import AuditLog
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    ApprovalStatus,
    ApprovalType,
    DisputeStatus,
    ProvisionalCreditStatus,
    SLAEventType,
)
from app.models.financial import ProvisionalCredit
from app.models.sla import SLAEvent
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.analytics_reports import (
    AnalystWorkloadItem,
    AnalyticsOverviewOut,
    DateTrendItem,
    DisputeAnalyticsOut,
    FinancialAnalyticsOut,
    KeyCountItem,
    MerchantCountItem,
    SLAAnalyticsOut,
    WorkforceAnalyticsOut,
)
from app.services.financial_service import run_financial_reconciliation

OPEN_STATUSES: tuple[DisputeStatus, ...] = (
    DisputeStatus.SUBMITTED,
    DisputeStatus.UNDER_REVIEW,
    DisputeStatus.INFO_REQUESTED,
    DisputeStatus.CHARGEBACK_RAISED,
    DisputeStatus.MERCHANT_RESPONDED,
    DisputeStatus.PRE_ARBITRATION,
)


def _utc_bounds(
    start_date: datetime | None, end_date: datetime | None
) -> tuple[datetime | None, datetime | None]:
    s = start_date
    e = end_date
    if s is not None and s.tzinfo is None:
        s = s.replace(tzinfo=timezone.utc)
    if e is not None and e.tzinfo is None:
        e = e.replace(tzinfo=timezone.utc)
    return s, e


def _dispute_filters(
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    status_filter: DisputeStatus | None = None,
    reason_code_id: uuid.UUID | None = None,
    analyst_id: uuid.UUID | None = None,
) -> list:
    s, e = _utc_bounds(start_date, end_date)
    conds = []
    if s is not None:
        conds.append(DisputeCase.created_at >= s)
    if e is not None:
        conds.append(DisputeCase.created_at <= e)
    if status_filter is not None:
        conds.append(DisputeCase.status == status_filter)
    if reason_code_id is not None:
        conds.append(DisputeCase.reason_code_id == reason_code_id)
    if analyst_id is not None:
        conds.append(DisputeCase.assigned_analyst_id == analyst_id)
    return conds


async def get_dispute_analytics(
    db: AsyncSession,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    status_filter: DisputeStatus | None = None,
    reason_code_id: uuid.UUID | None = None,
    analyst_id: uuid.UUID | None = None,
) -> DisputeAnalyticsOut:
    conds = _dispute_filters(
        start_date=start_date,
        end_date=end_date,
        status_filter=status_filter,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
    )

    status_rows = (
        await db.execute(
            select(DisputeCase.status, func.count(DisputeCase.id))
            .where(*conds)
            .group_by(DisputeCase.status)
        )
    ).all()

    total = 0
    open_count = 0
    resolved_count = 0
    closed_count = 0
    by_status: list[KeyCountItem] = []
    for st, cnt in status_rows:
        c = int(cnt)
        total += c
        if st in OPEN_STATUSES:
            open_count += c
        elif st == DisputeStatus.RESOLVED:
            resolved_count += c
        elif st == DisputeStatus.CLOSED:
            closed_count += c
        by_status.append(
            KeyCountItem(
                key=st.value,
                label=st.value.replace("_", " ").title(),
                count=c,
            )
        )

    rc_rows = (
        await db.execute(
            select(ReasonCode.code, ReasonCode.display_name, func.count(DisputeCase.id))
            .join(ReasonCode, DisputeCase.reason_code_id == ReasonCode.id)
            .where(*conds)
            .group_by(ReasonCode.code, ReasonCode.display_name)
        )
    ).all()
    by_reason = [
        KeyCountItem(key=code.value, label=name, count=int(cnt))
        for code, name, cnt in rc_rows
    ]

    day_col = cast(DisputeCase.created_at, Date)
    date_rows = (
        await db.execute(
            select(day_col.label("d"), func.count(DisputeCase.id))
            .where(*conds)
            .group_by(day_col)
            .order_by(day_col.asc())
        )
    ).all()
    by_date = [DateTrendItem(date=str(d), count=int(cnt)) for d, cnt in date_rows]

    merchant_rows = (
        await db.execute(
            select(
                Transaction.merchant_name,
                func.count(DisputeCase.id),
                func.coalesce(func.sum(DisputeCase.dispute_amount), 0),
            )
            .join(Transaction, DisputeCase.transaction_id == Transaction.id)
            .where(*conds)
            .group_by(Transaction.merchant_name)
            .order_by(func.count(DisputeCase.id).desc())
            .limit(10)
        )
    ).all()
    top_merchants = [
        MerchantCountItem(
            merchant_name=m,
            count=int(cnt),
            total_amount=Decimal(str(amt)),
        )
        for m, cnt, amt in merchant_rows
    ]

    return DisputeAnalyticsOut(
        total_disputes=total,
        open_disputes=open_count,
        resolved_disputes=resolved_count,
        closed_disputes=closed_count,
        by_status=by_status,
        by_reason_code=by_reason,
        by_date=by_date,
        top_merchants=top_merchants,
    )


async def get_sla_analytics(
    db: AsyncSession,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    reason_code_id: uuid.UUID | None = None,
    analyst_id: uuid.UUID | None = None,
) -> SLAAnalyticsOut:
    now = datetime.now(timezone.utc)
    warning_cutoff = now + timedelta(hours=48)
    conds = _dispute_filters(
        start_date=start_date,
        end_date=end_date,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
    )

    rows = (
        await db.execute(
            select(
                DisputeCase.status,
                DisputeCase.sla_due_at,
                DisputeCase.created_at,
                DisputeCase.resolved_at,
            ).where(*conds, DisputeCase.sla_due_at.is_not(None))
        )
    ).all()

    total_sla = len(rows)
    on_track = 0
    at_risk = 0
    breached = 0
    resolution_hours: list[float] = []

    for st, due_at, created_at, resolved_at in rows:
        if resolved_at is not None and created_at is not None:
            resolution_hours.append((resolved_at - created_at).total_seconds() / 3600.0)
        if st in OPEN_STATUSES:
            if due_at <= now:
                breached += 1
            elif due_at <= warning_cutoff:
                at_risk += 1
            else:
                on_track += 1
        else:
            # Closed/resolved: compliant if resolved before due_at (or no breach recorded)
            if resolved_at is not None and due_at is not None and resolved_at > due_at:
                breached += 1
            else:
                on_track += 1

    compliant = total_sla - breached
    compliance_pct = round((compliant / total_sla) * 100.0, 2) if total_sla > 0 else 100.0
    avg_res = (
        round(sum(resolution_hours) / len(resolution_hours), 2)
        if resolution_hours
        else None
    )

    s, e = _utc_bounds(start_date, end_date)
    breach_conds = [SLAEvent.event_type == SLAEventType.BREACHED]
    if s is not None:
        breach_conds.append(SLAEvent.event_at >= s)
    if e is not None:
        breach_conds.append(SLAEvent.event_at <= e)
    b_day = cast(SLAEvent.event_at, Date)
    breach_rows = (
        await db.execute(
            select(b_day.label("d"), func.count(SLAEvent.id))
            .where(*breach_conds)
            .group_by(b_day)
            .order_by(b_day.asc())
        )
    ).all()
    breach_trends = [DateTrendItem(date=str(d), count=int(cnt)) for d, cnt in breach_rows]

    return SLAAnalyticsOut(
        total_sla_cases=total_sla,
        on_track_cases=on_track,
        at_risk_cases=at_risk,
        breached_cases=breached,
        sla_compliance_percentage=compliance_pct,
        avg_resolution_hours=avg_res,
        breach_trends=breach_trends,
    )


async def get_financial_analytics(
    db: AsyncSession,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> FinancialAnalyticsOut:
    s, e = _utc_bounds(start_date, end_date)
    pc_conds = []
    app_conds = [ApprovalRequest.approval_type == ApprovalType.WRITE_OFF]
    if s is not None:
        pc_conds.append(ProvisionalCredit.requested_at >= s)
        app_conds.append(ApprovalRequest.created_at >= s)
    if e is not None:
        pc_conds.append(ProvisionalCredit.requested_at <= e)
        app_conds.append(ApprovalRequest.created_at <= e)

    pc_rows = (
        await db.execute(
            select(
                ProvisionalCredit.status,
                func.count(ProvisionalCredit.id),
                func.coalesce(func.sum(ProvisionalCredit.amount), 0),
            )
            .where(*pc_conds)
            .group_by(ProvisionalCredit.status)
        )
    ).all()

    counts: dict[ProvisionalCreditStatus, int] = {}
    sums: dict[ProvisionalCreditStatus, Decimal] = {}
    for st, cnt, amt in pc_rows:
        counts[st] = int(cnt)
        sums[st] = Decimal(str(amt))

    wo_rows = (
        await db.execute(
            select(
                ApprovalRequest.status,
                func.count(ApprovalRequest.id),
                func.coalesce(func.sum(ApprovalRequest.requested_amount), 0),
            )
            .where(*app_conds)
            .group_by(ApprovalRequest.status)
        )
    ).all()
    wo_counts: dict[ApprovalStatus, int] = {}
    wo_sums: dict[ApprovalStatus, Decimal] = {}
    for st, cnt, amt in wo_rows:
        wo_counts[st] = int(cnt)
        wo_sums[st] = Decimal(str(amt))

    recon = await run_financial_reconciliation(db)

    return FinancialAnalyticsOut(
        credits_requested=counts.get(ProvisionalCreditStatus.REQUESTED, 0),
        credits_posted=counts.get(ProvisionalCreditStatus.POSTED, 0),
        credits_reversed=counts.get(ProvisionalCreditStatus.REVERSED, 0),
        credits_failed=counts.get(ProvisionalCreditStatus.FAILED, 0),
        total_posted_amount=sums.get(ProvisionalCreditStatus.POSTED, Decimal("0.00")),
        total_reversed_amount=sums.get(ProvisionalCreditStatus.REVERSED, Decimal("0.00")),
        total_write_off_amount=wo_sums.get(ApprovalStatus.APPROVED, Decimal("0.00")),
        approved_write_offs=wo_counts.get(ApprovalStatus.APPROVED, 0),
        rejected_write_offs=wo_counts.get(ApprovalStatus.REJECTED, 0),
        reconciliation_mismatches=recon.mismatch_count,
    )


async def get_workforce_analytics(
    db: AsyncSession,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> WorkforceAnalyticsOut:
    conds = _dispute_filters(start_date=start_date, end_date=end_date)
    rows = (
        await db.execute(
            select(
                User.id,
                User.full_name,
                DisputeCase.status,
                DisputeCase.assigned_at,
                DisputeCase.resolved_at,
            )
            .join(User, DisputeCase.assigned_analyst_id == User.id)
            .where(*conds)
        )
    ).all()

    by_analyst: dict[str, dict] = {}
    for uid, full_name, st, assigned_at, resolved_at in rows:
        key = str(uid)
        bucket = by_analyst.setdefault(
            key,
            {
                "analyst_id": key,
                "analyst_name": full_name,
                "open": 0,
                "resolved": 0,
                "hours": [],
            },
        )
        if st in OPEN_STATUSES:
            bucket["open"] += 1
        else:
            bucket["resolved"] += 1
            if assigned_at is not None and resolved_at is not None:
                bucket["hours"].append((resolved_at - assigned_at).total_seconds() / 3600.0)

    workloads = [
        AnalystWorkloadItem(
            analyst_id=v["analyst_id"],
            analyst_name=v["analyst_name"],
            assigned_open_cases=v["open"],
            resolved_cases=v["resolved"],
            avg_handling_hours=(
                round(sum(v["hours"]) / len(v["hours"]), 2) if v["hours"] else None
            ),
        )
        for v in by_analyst.values()
    ]

    s, e = _utc_bounds(start_date, end_date)
    reassign_conds = [AuditLog.action == "CASE_REASSIGNED"]
    if s is not None:
        reassign_conds.append(AuditLog.created_at >= s)
    if e is not None:
        reassign_conds.append(AuditLog.created_at <= e)
    reassign_count = int(
        (await db.execute(select(func.count(AuditLog.id)).where(*reassign_conds))).scalar_one()
        or 0
    )

    return WorkforceAnalyticsOut(
        analyst_workloads=workloads,
        total_reassignments=reassign_count,
    )


async def get_analytics_overview(
    db: AsyncSession,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    status_filter: DisputeStatus | None = None,
    reason_code_id: uuid.UUID | None = None,
    analyst_id: uuid.UUID | None = None,
) -> AnalyticsOverviewOut:
    disputes = await get_dispute_analytics(
        db,
        start_date=start_date,
        end_date=end_date,
        status_filter=status_filter,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
    )
    sla = await get_sla_analytics(
        db,
        start_date=start_date,
        end_date=end_date,
        reason_code_id=reason_code_id,
        analyst_id=analyst_id,
    )
    financial = await get_financial_analytics(
        db, start_date=start_date, end_date=end_date
    )
    workforce = await get_workforce_analytics(
        db, start_date=start_date, end_date=end_date
    )
    return AnalyticsOverviewOut(
        disputes=disputes,
        sla=sla,
        financial=financial,
        workforce=workforce,
    )
