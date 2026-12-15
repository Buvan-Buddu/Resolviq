from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.approval import ApprovalRequest
from app.models.audit import AuditLog
from app.models.case_management import CaseAction
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    ApprovalStatus,
    ApprovalType,
    DisputeStatus,
    ProvisionalCreditStatus,
    SLAEventType,
)
from app.models.financial import ProvisionalCredit
from app.models.sla import SLAConfig, SLAEvent
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.analytics_reports import (
    AuditLogListResponse,
    AuditLogOut,
    ReportPreviewResponse,
    ReportType,
)
from app.services.analytics_service import OPEN_STATUSES, get_workforce_analytics
from app.services.financial_service import run_financial_reconciliation

REPORT_TITLES: dict[ReportType, str] = {
    ReportType.DISPUTE_SUMMARY: "Dispute Summary Report",
    ReportType.DISPUTE_LIFECYCLE: "Dispute Lifecycle Report",
    ReportType.SLA_COMPLIANCE: "SLA Compliance Report",
    ReportType.SLA_BREACH: "SLA Breach Report",
    ReportType.PROVISIONAL_CREDIT: "Provisional Credit Report",
    ReportType.WRITE_OFF: "Write-Off Report",
    ReportType.FINANCIAL_RECONCILIATION: "Financial Reconciliation Report",
    ReportType.ANALYST_PERFORMANCE: "Analyst Performance Report",
    ReportType.SUPERVISOR_APPROVAL: "Supervisor Approval Report",
    ReportType.AUDIT_ACTIVITY: "Audit Activity Report",
}


def _utc(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _fmt_dt(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return _utc(dt).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fmt_money(val: Decimal | float | int | None) -> str:
    if val is None:
        return ""
    return f"{Decimal(str(val)):.2f}"


async def generate_report_rows(
    db: AsyncSession,
    *,
    report_type: ReportType,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    status_filter: str | None = None,
    reason_code_id: uuid.UUID | None = None,
    analyst_id: uuid.UUID | None = None,
    supervisor_id: uuid.UUID | None = None,
    financial_status: str | None = None,
    page: int = 1,
    page_size: int = 50,
    unbounded: bool = False,
) -> ReportPreviewResponse:
    s = _utc(start_date)
    e = _utc(end_date)
    offset = 0 if unbounded else max(page - 1, 0) * page_size
    limit = None if unbounded else page_size

    if report_type == ReportType.DISPUTE_SUMMARY:
        columns = [
            "case_reference",
            "status",
            "reason_code",
            "merchant_name",
            "dispute_amount",
            "currency",
            "assigned_analyst",
            "created_at",
            "sla_due_at",
        ]
        conds = []
        if s:
            conds.append(DisputeCase.created_at >= s)
        if e:
            conds.append(DisputeCase.created_at <= e)
        if status_filter:
            conds.append(DisputeCase.status == DisputeStatus(status_filter))
        if reason_code_id:
            conds.append(DisputeCase.reason_code_id == reason_code_id)
        if analyst_id:
            conds.append(DisputeCase.assigned_analyst_id == analyst_id)

        total = int(
            (await db.execute(select(func.count(DisputeCase.id)).where(*conds))).scalar_one()
            or 0
        )
        q = (
            select(
                DisputeCase.case_reference,
                DisputeCase.status,
                ReasonCode.code,
                Transaction.merchant_name,
                DisputeCase.dispute_amount,
                DisputeCase.currency,
                User.full_name,
                DisputeCase.created_at,
                DisputeCase.sla_due_at,
            )
            .join(ReasonCode, DisputeCase.reason_code_id == ReasonCode.id)
            .join(Transaction, DisputeCase.transaction_id == Transaction.id)
            .outerjoin(User, DisputeCase.assigned_analyst_id == User.id)
            .where(*conds)
            .order_by(DisputeCase.created_at.desc())
        )
        if not unbounded:
            q = q.offset(offset).limit(limit)
        data = (await db.execute(q)).all()
        rows = [
            {
                "case_reference": r[0],
                "status": r[1].value,
                "reason_code": r[2].value,
                "merchant_name": r[3],
                "dispute_amount": _fmt_money(r[4]),
                "currency": r[5],
                "assigned_analyst": r[6] or "Unassigned",
                "created_at": _fmt_dt(r[7]),
                "sla_due_at": _fmt_dt(r[8]),
            }
            for r in data
        ]

    elif report_type == ReportType.DISPUTE_LIFECYCLE:
        columns = [
            "case_reference",
            "action_type",
            "previous_status",
            "new_status",
            "actor_email",
            "description",
            "created_at",
        ]
        conds = []
        if s:
            conds.append(CaseAction.created_at >= s)
        if e:
            conds.append(CaseAction.created_at <= e)
        if status_filter:
            conds.append(CaseAction.new_status == DisputeStatus(status_filter))
        if reason_code_id:
            conds.append(DisputeCase.reason_code_id == reason_code_id)
        if analyst_id:
            conds.append(CaseAction.actor_id == analyst_id)

        total = int(
            (
                await db.execute(
                    select(func.count(CaseAction.id))
                    .join(DisputeCase, CaseAction.dispute_id == DisputeCase.id)
                    .where(*conds)
                )
            ).scalar_one()
            or 0
        )
        q = (
            select(
                DisputeCase.case_reference,
                CaseAction.action_type,
                CaseAction.previous_status,
                CaseAction.new_status,
                User.email,
                CaseAction.description,
                CaseAction.created_at,
            )
            .join(DisputeCase, CaseAction.dispute_id == DisputeCase.id)
            .outerjoin(User, CaseAction.actor_id == User.id)
            .where(*conds)
            .order_by(CaseAction.created_at.desc())
        )
        if not unbounded:
            q = q.offset(offset).limit(limit)
        data = (await db.execute(q)).all()
        rows = [
            {
                "case_reference": r[0],
                "action_type": r[1],
                "previous_status": r[2].value if r[2] else "",
                "new_status": r[3].value if r[3] else "",
                "actor_email": r[4] or "system",
                "description": r[5],
                "created_at": _fmt_dt(r[6]),
            }
            for r in data
        ]

    elif report_type == ReportType.SLA_COMPLIANCE:
        columns = [
            "case_reference",
            "status",
            "reason_code",
            "sla_started_at",
            "sla_due_at",
            "resolved_at",
            "sla_state",
        ]
        now = datetime.now(timezone.utc)
        conds = [DisputeCase.sla_due_at.is_not(None)]
        if s:
            conds.append(DisputeCase.created_at >= s)
        if e:
            conds.append(DisputeCase.created_at <= e)
        if status_filter:
            conds.append(DisputeCase.status == DisputeStatus(status_filter))
        if reason_code_id:
            conds.append(DisputeCase.reason_code_id == reason_code_id)
        if analyst_id:
            conds.append(DisputeCase.assigned_analyst_id == analyst_id)

        total = int(
            (await db.execute(select(func.count(DisputeCase.id)).where(*conds))).scalar_one()
            or 0
        )
        q = (
            select(
                DisputeCase.case_reference,
                DisputeCase.status,
                ReasonCode.code,
                DisputeCase.sla_started_at,
                DisputeCase.sla_due_at,
                DisputeCase.resolved_at,
            )
            .join(ReasonCode, DisputeCase.reason_code_id == ReasonCode.id)
            .where(*conds)
            .order_by(DisputeCase.sla_due_at.asc())
        )
        if not unbounded:
            q = q.offset(offset).limit(limit)
        data = (await db.execute(q)).all()
        rows = []
        for ref, st, rc, started, due, resolved in data:
            if st in OPEN_STATUSES:
                state = "BREACHED" if due <= now else "ON_TRACK"
            else:
                state = "BREACHED" if (resolved and due and resolved > due) else "COMPLIANT"
            rows.append(
                {
                    "case_reference": ref,
                    "status": st.value,
                    "reason_code": rc.value,
                    "sla_started_at": _fmt_dt(started),
                    "sla_due_at": _fmt_dt(due),
                    "resolved_at": _fmt_dt(resolved),
                    "sla_state": state,
                }
            )

    elif report_type == ReportType.SLA_BREACH:
        columns = [
            "case_reference",
            "event_type",
            "reason_code",
            "sla_duration_hours",
            "warning_threshold_hours",
            "event_at",
        ]
        conds = [SLAEvent.event_type == SLAEventType.BREACHED]
        if s:
            conds.append(SLAEvent.event_at >= s)
        if e:
            conds.append(SLAEvent.event_at <= e)
        if reason_code_id:
            conds.append(DisputeCase.reason_code_id == reason_code_id)
        if analyst_id:
            conds.append(DisputeCase.assigned_analyst_id == analyst_id)

        total = int(
            (
                await db.execute(
                    select(func.count(SLAEvent.id))
                    .join(DisputeCase, SLAEvent.dispute_id == DisputeCase.id)
                    .where(*conds)
                )
            ).scalar_one()
            or 0
        )
        q = (
            select(
                DisputeCase.case_reference,
                SLAEvent.event_type,
                ReasonCode.code,
                SLAConfig.sla_duration_hours,
                SLAConfig.warning_threshold_hours,
                SLAEvent.event_at,
            )
            .join(DisputeCase, SLAEvent.dispute_id == DisputeCase.id)
            .join(ReasonCode, DisputeCase.reason_code_id == ReasonCode.id)
            .join(SLAConfig, SLAEvent.sla_config_id == SLAConfig.id)
            .where(*conds)
            .order_by(SLAEvent.event_at.desc())
        )
        if not unbounded:
            q = q.offset(offset).limit(limit)
        data = (await db.execute(q)).all()
        rows = [
            {
                "case_reference": r[0],
                "event_type": r[1].value,
                "reason_code": r[2].value,
                "sla_duration_hours": r[3],
                "warning_threshold_hours": r[4],
                "event_at": _fmt_dt(r[5]),
            }
            for r in data
        ]

    elif report_type == ReportType.PROVISIONAL_CREDIT:
        columns = [
            "reference_id",
            "case_reference",
            "amount",
            "currency",
            "status",
            "external_cms_ref",
            "requested_at",
            "posted_at",
            "reversed_at",
        ]
        conds = []
        if s:
            conds.append(ProvisionalCredit.requested_at >= s)
        if e:
            conds.append(ProvisionalCredit.requested_at <= e)
        if financial_status:
            conds.append(ProvisionalCredit.status == ProvisionalCreditStatus(financial_status))
        if status_filter:
            conds.append(DisputeCase.status == DisputeStatus(status_filter))

        total = int(
            (
                await db.execute(
                    select(func.count(ProvisionalCredit.id))
                    .join(DisputeCase, ProvisionalCredit.dispute_id == DisputeCase.id)
                    .where(*conds)
                )
            ).scalar_one()
            or 0
        )
        q = (
            select(
                ProvisionalCredit.reference_id,
                DisputeCase.case_reference,
                ProvisionalCredit.amount,
                ProvisionalCredit.currency,
                ProvisionalCredit.status,
                ProvisionalCredit.external_cms_ref,
                ProvisionalCredit.requested_at,
                ProvisionalCredit.posted_at,
                ProvisionalCredit.reversed_at,
            )
            .join(DisputeCase, ProvisionalCredit.dispute_id == DisputeCase.id)
            .where(*conds)
            .order_by(ProvisionalCredit.requested_at.desc())
        )
        if not unbounded:
            q = q.offset(offset).limit(limit)
        data = (await db.execute(q)).all()
        rows = [
            {
                "reference_id": r[0],
                "case_reference": r[1],
                "amount": _fmt_money(r[2]),
                "currency": r[3],
                "status": r[4].value,
                "external_cms_ref": r[5] or "",
                "requested_at": _fmt_dt(r[6]),
                "posted_at": _fmt_dt(r[7]),
                "reversed_at": _fmt_dt(r[8]),
            }
            for r in data
        ]

    elif report_type == ReportType.WRITE_OFF:
        columns = [
            "approval_reference",
            "case_reference",
            "requested_amount",
            "currency",
            "status",
            "reason",
            "created_at",
            "decided_at",
            "write_off_processed_at",
        ]
        conds = [ApprovalRequest.approval_type == ApprovalType.WRITE_OFF]
        if s:
            conds.append(ApprovalRequest.created_at >= s)
        if e:
            conds.append(ApprovalRequest.created_at <= e)
        if financial_status:
            conds.append(ApprovalRequest.status == ApprovalStatus(financial_status))
        if analyst_id:
            conds.append(ApprovalRequest.requested_by_id == analyst_id)
        if supervisor_id:
            conds.append(ApprovalRequest.approved_by_id == supervisor_id)

        total = int(
            (await db.execute(select(func.count(ApprovalRequest.id)).where(*conds))).scalar_one()
            or 0
        )
        q = (
            select(
                ApprovalRequest.approval_reference,
                DisputeCase.case_reference,
                ApprovalRequest.requested_amount,
                ApprovalRequest.currency,
                ApprovalRequest.status,
                ApprovalRequest.reason,
                ApprovalRequest.created_at,
                ApprovalRequest.decided_at,
                ApprovalRequest.write_off_processed_at,
            )
            .join(DisputeCase, ApprovalRequest.dispute_id == DisputeCase.id)
            .where(*conds)
            .order_by(ApprovalRequest.created_at.desc())
        )
        if not unbounded:
            q = q.offset(offset).limit(limit)
        data = (await db.execute(q)).all()
        rows = [
            {
                "approval_reference": r[0],
                "case_reference": r[1],
                "requested_amount": _fmt_money(r[2]),
                "currency": r[3],
                "status": r[4].value,
                "reason": r[5],
                "created_at": _fmt_dt(r[6]),
                "decided_at": _fmt_dt(r[7]),
                "write_off_processed_at": _fmt_dt(r[8]),
            }
            for r in data
        ]

    elif report_type == ReportType.FINANCIAL_RECONCILIATION:
        columns = [
            "checked_at",
            "dispute_id",
            "provisional_credit_id",
            "reference_id",
            "issue_type",
            "details",
        ]
        recon = await run_financial_reconciliation(db)
        all_rows = [
            {
                "checked_at": _fmt_dt(recon.checked_at),
                "dispute_id": str(m.dispute_id) if m.dispute_id else "",
                "provisional_credit_id": str(m.provisional_credit_id) if m.provisional_credit_id else "",
                "reference_id": m.reference_id or "",
                "issue_type": m.issue_type,
                "details": m.details,
            }
            for m in recon.mismatches
        ]
        total = len(all_rows)
        rows = all_rows if unbounded else all_rows[offset : offset + page_size]

    elif report_type == ReportType.ANALYST_PERFORMANCE:
        columns = [
            "analyst_id",
            "analyst_name",
            "assigned_open_cases",
            "resolved_cases",
            "avg_handling_hours",
        ]
        wf = await get_workforce_analytics(db, start_date=s, end_date=e)
        all_rows = [
            {
                "analyst_id": w.analyst_id,
                "analyst_name": w.analyst_name,
                "assigned_open_cases": w.assigned_open_cases,
                "resolved_cases": w.resolved_cases,
                "avg_handling_hours": w.avg_handling_hours if w.avg_handling_hours is not None else "",
            }
            for w in wf.analyst_workloads
        ]
        total = len(all_rows)
        rows = all_rows if unbounded else all_rows[offset : offset + page_size]

    elif report_type == ReportType.SUPERVISOR_APPROVAL:
        columns = [
            "approval_reference",
            "approval_type",
            "case_reference",
            "requested_amount",
            "currency",
            "status",
            "decision_notes",
            "created_at",
            "decided_at",
        ]
        conds = []
        if s:
            conds.append(ApprovalRequest.created_at >= s)
        if e:
            conds.append(ApprovalRequest.created_at <= e)
        if status_filter:
            conds.append(ApprovalRequest.status == ApprovalStatus(status_filter))
        if analyst_id:
            conds.append(ApprovalRequest.requested_by_id == analyst_id)
        if supervisor_id:
            conds.append(ApprovalRequest.approved_by_id == supervisor_id)

        total = int(
            (await db.execute(select(func.count(ApprovalRequest.id)).where(*conds))).scalar_one()
            or 0
        )
        q = (
            select(
                ApprovalRequest.approval_reference,
                ApprovalRequest.approval_type,
                DisputeCase.case_reference,
                ApprovalRequest.requested_amount,
                ApprovalRequest.currency,
                ApprovalRequest.status,
                ApprovalRequest.decision_notes,
                ApprovalRequest.created_at,
                ApprovalRequest.decided_at,
            )
            .join(DisputeCase, ApprovalRequest.dispute_id == DisputeCase.id)
            .where(*conds)
            .order_by(ApprovalRequest.created_at.desc())
        )
        if not unbounded:
            q = q.offset(offset).limit(limit)
        data = (await db.execute(q)).all()
        rows = [
            {
                "approval_reference": r[0],
                "approval_type": r[1].value,
                "case_reference": r[2],
                "requested_amount": _fmt_money(r[3]),
                "currency": r[4],
                "status": r[5].value,
                "decision_notes": r[6] or "",
                "created_at": _fmt_dt(r[7]),
                "decided_at": _fmt_dt(r[8]),
            }
            for r in data
        ]

    else:  # ReportType.AUDIT_ACTIVITY
        columns = [
            "created_at",
            "actor_email",
            "action",
            "entity_type",
            "entity_id",
        ]
        conds = []
        if s:
            conds.append(AuditLog.created_at >= s)
        if e:
            conds.append(AuditLog.created_at <= e)
        if status_filter:
            conds.append(AuditLog.action == status_filter)
        if analyst_id:
            conds.append(AuditLog.actor_id == analyst_id)

        total = int(
            (await db.execute(select(func.count(AuditLog.id)).where(*conds))).scalar_one()
            or 0
        )
        q = (
            select(
                AuditLog.created_at,
                User.email,
                AuditLog.action,
                AuditLog.entity_type,
                AuditLog.entity_id,
            )
            .outerjoin(User, AuditLog.actor_id == User.id)
            .where(*conds)
            .order_by(AuditLog.created_at.desc())
        )
        if not unbounded:
            q = q.offset(offset).limit(limit)
        data = (await db.execute(q)).all()
        rows = [
            {
                "created_at": _fmt_dt(r[0]),
                "actor_email": r[1] or "system",
                "action": r[2],
                "entity_type": r[3],
                "entity_id": str(r[4]),
            }
            for r in data
        ]

    return ReportPreviewResponse(
        report_type=report_type,
        title=REPORT_TITLES[report_type],
        columns=columns,
        rows=rows,
        total=total,
        page=page,
        page_size=page_size,
    )


async def list_audit_logs(
    db: AsyncSession,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    actor_id: uuid.UUID | None = None,
    action: str | None = None,
    entity_type: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> AuditLogListResponse:
    s = _utc(start_date)
    e = _utc(end_date)
    conds = []
    if s:
        conds.append(AuditLog.created_at >= s)
    if e:
        conds.append(AuditLog.created_at <= e)
    if actor_id:
        conds.append(AuditLog.actor_id == actor_id)
    if action:
        conds.append(AuditLog.action == action)
    if entity_type:
        conds.append(AuditLog.entity_type == entity_type)

    total = int(
        (await db.execute(select(func.count(AuditLog.id)).where(*conds))).scalar_one()
        or 0
    )
    offset = max(page - 1, 0) * page_size
    rows = (
        await db.execute(
            select(AuditLog, User.email)
            .outerjoin(User, AuditLog.actor_id == User.id)
            .where(*conds)
            .order_by(AuditLog.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
    ).all()

    items = [
        AuditLogOut(
            id=log.id,
            actor_id=log.actor_id,
            actor_email=email,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            before_data=log.before_data,
            after_data=log.after_data,
            request_metadata=log.request_metadata,
            created_at=log.created_at,
        )
        for log, email in rows
    ]
    return AuditLogListResponse(items=items, total=total, page=page, page_size=page_size)
