# ResolvIQ SLA Calculation Rules

Implemented on the backend in `app/services/sla_service.py` (`compute_sla_metadata`) using UTC-aware timestamps:

1. **Null Deadlines:** If `sla_due_at` is `None`, returns `sla_status="NONE"`, `is_overdue=False`.
2. **Resolved / Closed Cases:** Returns `sla_status="ON_TRACK"`, `is_overdue=False`.
3. **Breached (`BREACHED`):** `sla_due_at <= now(UTC)` -> `is_overdue=True`, `remaining_seconds <= 0`.
4. **At Risk (`AT_RISK`):** `0 < remaining_seconds <= warning_threshold_hours * 3600` (default warning window: 48 hours / 2 days).
5. **On Track (`ON_TRACK`):** `remaining_seconds > warning_threshold_hours * 3600`.
6. **Default Queue Ordering:** `GET /api/v1/analyst/cases` orders by `sla_due_at ASC NULLS LAST` so breached and soonest-due cases appear first.
