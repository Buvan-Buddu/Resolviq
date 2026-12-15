from datetime import datetime, timezone

from app.models.dispute import DisputeCase
from app.models.enums import DisputeStatus
from app.schemas.analyst import SLAMetadataResponse

DEFAULT_WARNING_THRESHOLD_HOURS = 48  # 2 days per Phase 4 specification


def compute_sla_metadata(
    dispute: DisputeCase,
    *,
    now: datetime | None = None,
) -> SLAMetadataResponse:
    """Calculate UTC-aware SLA status, remaining duration, and overdue flag."""
    current_utc = now or datetime.now(timezone.utc)
    warning_hours = (
        dispute.reason_code.sla_config.warning_threshold_hours
        if dispute.reason_code and dispute.reason_code.sla_config
        else DEFAULT_WARNING_THRESHOLD_HOURS
    )
    # Enforce minimum 48h (2 days) warning window if configured threshold is larger or smaller
    effective_warning_hours = min(warning_hours, DEFAULT_WARNING_THRESHOLD_HOURS) if warning_hours > 0 else DEFAULT_WARNING_THRESHOLD_HOURS

    if dispute.sla_due_at is None:
        return SLAMetadataResponse(
            sla_started_at=dispute.sla_started_at,
            sla_due_at=None,
            remaining_seconds=None,
            sla_status="NONE",
            warning_threshold_hours=effective_warning_hours,
            is_overdue=False,
        )

    due_utc = dispute.sla_due_at
    if due_utc.tzinfo is None:
        due_utc = due_utc.replace(tzinfo=timezone.utc)

    remaining_seconds = int((due_utc - current_utc).total_seconds())

    if dispute.status in {DisputeStatus.RESOLVED, DisputeStatus.CLOSED}:
        return SLAMetadataResponse(
            sla_started_at=dispute.sla_started_at,
            sla_due_at=due_utc,
            remaining_seconds=max(remaining_seconds, 0),
            sla_status="ON_TRACK",
            warning_threshold_hours=effective_warning_hours,
            is_overdue=False,
        )

    if remaining_seconds <= 0:
        return SLAMetadataResponse(
            sla_started_at=dispute.sla_started_at,
            sla_due_at=due_utc,
            remaining_seconds=remaining_seconds,
            sla_status="BREACHED",
            warning_threshold_hours=effective_warning_hours,
            is_overdue=True,
        )

    if remaining_seconds <= effective_warning_hours * 3600:
        return SLAMetadataResponse(
            sla_started_at=dispute.sla_started_at,
            sla_due_at=due_utc,
            remaining_seconds=remaining_seconds,
            sla_status="AT_RISK",
            warning_threshold_hours=effective_warning_hours,
            is_overdue=False,
        )

    return SLAMetadataResponse(
        sla_started_at=dispute.sla_started_at,
        sla_due_at=due_utc,
        remaining_seconds=remaining_seconds,
        sla_status="ON_TRACK",
        warning_threshold_hours=effective_warning_hours,
        is_overdue=False,
    )
