import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.case_management import CaseAction
from app.models.dispute import DisputeCase, ReasonCode
from app.models.enums import (
    OPEN_DISPUTE_STATUSES,
    CaseActionType,
    NotificationType,
    RoleCode,
    SLAEventType,
)
from app.models.sla import SLAEvent
from app.models.user import Role, User, UserRole
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_in_app_notification
from app.services.sla_service import compute_sla_metadata


@dataclass(frozen=True)
class SLAMonitoringSummary:
    scanned_open_cases: int
    at_risk_detected: int
    breached_detected: int
    escalations_created: int


async def _get_active_supervisor_ids(db: AsyncSession) -> list[uuid.UUID]:
    rows = (
        await db.scalars(
            select(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(User.is_active.is_(True), Role.code == RoleCode.DISPUTE_SUPERVISOR)
            .distinct()
        )
    ).all()
    return list(rows)


async def run_sla_monitoring_scan(
    db: AsyncSession,
    *,
    mode: str = "ALL",  # ALL | AT_RISK | BREACHED
    now: datetime | None = None,
) -> SLAMonitoringSummary:
    """Idempotently scan open disputes for AT_RISK and BREACHED SLA states."""
    current_utc = now or datetime.now(timezone.utc)

    open_cases = (
        await db.scalars(
            select(DisputeCase)
            .options(
                selectinload(DisputeCase.reason_code).selectinload(ReasonCode.sla_config),
                selectinload(DisputeCase.sla_events),
            )
            .where(
                DisputeCase.status.in_(OPEN_DISPUTE_STATUSES),
                DisputeCase.sla_due_at.is_not(None),
            )
        )
    ).all()

    supervisor_ids = await _get_active_supervisor_ids(db)
    at_risk_count = 0
    breached_count = 0
    escalations_count = 0

    for dispute in open_cases:
        if dispute.reason_code.sla_config is None:
            continue

        sla = compute_sla_metadata(dispute, now=current_utc)
        existing_types = {ev.event_type for ev in dispute.sla_events}
        sla_config_id = dispute.reason_code.sla_config.id

        if sla.sla_status == "AT_RISK" and mode in {"ALL", "AT_RISK"}:
            at_risk_count += 1
            if SLAEventType.WARNING_THRESHOLD_REACHED not in existing_types:
                db.add(
                    SLAEvent(
                        dispute_id=dispute.id,
                        sla_config_id=sla_config_id,
                        event_type=SLAEventType.WARNING_THRESHOLD_REACHED,
                        event_at=current_utc,
                        notes=f"Case {dispute.case_reference} entered AT_RISK SLA window.",
                    )
                )
                if dispute.assigned_analyst_id:
                    await create_in_app_notification(
                        db,
                        recipient_id=dispute.assigned_analyst_id,
                        dispute_id=dispute.id,
                        notification_type=NotificationType.SLA_WARNING,
                        message=f"SLA warning: {dispute.case_reference} is nearing its deadline.",
                    )

        elif sla.sla_status == "BREACHED" and mode in {"ALL", "BREACHED"}:
            breached_count += 1
            if SLAEventType.BREACHED not in existing_types:
                db.add(
                    SLAEvent(
                        dispute_id=dispute.id,
                        sla_config_id=sla_config_id,
                        event_type=SLAEventType.BREACHED,
                        event_at=current_utc,
                        notes=f"Case {dispute.case_reference} breached SLA deadline.",
                    )
                )
                db.add(
                    CaseAction(
                        dispute_id=dispute.id,
                        actor_id=None,
                        action_type=CaseActionType.STATUS_CHANGED,
                        previous_status=dispute.status,
                        new_status=dispute.status,
                        description=f"Automated SLA breach escalation triggered for {dispute.case_reference}.",
                    )
                )
                await record_audit_log(
                    db,
                    action="SLA_BREACH_ESCALATED",
                    entity_type="DisputeCase",
                    entity_id=dispute.id,
                    actor_id=None,
                    after_data={"case_reference": dispute.case_reference, "sla_status": "BREACHED"},
                )
                for sup_id in supervisor_ids:
                    await create_in_app_notification(
                        db,
                        recipient_id=sup_id,
                        dispute_id=dispute.id,
                        notification_type=NotificationType.SLA_BREACH,
                        message=f"SLA BREACH: {dispute.case_reference} requires supervisor attention.",
                    )
                escalations_count += 1

    await db.commit()
    return SLAMonitoringSummary(
        scanned_open_cases=len(open_cases),
        at_risk_detected=at_risk_count,
        breached_detected=breached_count,
        escalations_created=escalations_count,
    )


async def escalate_case_to_supervisor(
    db: AsyncSession,
    *,
    dispute_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    notes: str,
    request: Request | None = None,
) -> SLAEvent:
    """Manually or automatically escalate a dispute case without duplicating BREACHED events."""
    dispute = await db.scalar(
        select(DisputeCase)
        .options(
            selectinload(DisputeCase.reason_code).selectinload(ReasonCode.sla_config),
            selectinload(DisputeCase.sla_events),
        )
        .where(DisputeCase.id == dispute_id)
    )
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute case not found.")
    if dispute.reason_code.sla_config is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SLA config missing.")

    existing_breach = next(
        (ev for ev in dispute.sla_events if ev.event_type == SLAEventType.BREACHED),
        None,
    )
    if existing_breach is not None:
        return existing_breach

    now = datetime.now(timezone.utc)
    ev = SLAEvent(
        dispute_id=dispute.id,
        sla_config_id=dispute.reason_code.sla_config.id,
        event_type=SLAEventType.BREACHED,
        event_at=now,
        notes=notes.strip(),
    )
    db.add(ev)
    db.add(
        CaseAction(
            dispute_id=dispute.id,
            actor_id=actor_id,
            action_type=CaseActionType.STATUS_CHANGED,
            previous_status=dispute.status,
            new_status=dispute.status,
            description=f"Supervisor escalation recorded: {notes.strip()}",
        )
    )
    await record_audit_log(
        db,
        action="SUPERVISOR_CASE_ESCALATED",
        entity_type="DisputeCase",
        entity_id=dispute.id,
        actor_id=actor_id,
        after_data={"notes": notes.strip()},
        request=request,
    )
    await db.commit()
    await db.refresh(ev)
    return ev
