# SLA Escalation Workflow

1. `resolviq.detect_breached_cases` / `resolviq.monitor_sla_deadlines` identifies expired open disputes.
2. `escalate_case_to_supervisor` (also exposed manually via `POST /api/v1/supervisor/cases/{case_id}/escalate`) records a single `BREACHED` `SLAEvent` if not already present, logs `CaseAction` and `AuditLog`, and notifies active `DISPUTE_SUPERVISOR` users.
3. `resolviq.recover_sla_monitoring` catches any missed transitions idempotently.
