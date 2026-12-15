# SLA Automation Engine

## Architecture (`app/services/sla_automation_service.py` & `app/tasks/sla_tasks.py`)
Extends `app/services/sla_service.py` (`compute_sla_metadata`) with automated periodic scanning via Celery and Redis Beat:
- **Schedule:** `resolviq.monitor_sla_deadlines` runs every 15 minutes (`900.0` seconds) via Celery Beat.
- **AT_RISK Detection:** Open disputes with `<= 48 hours` (2 days) remaining receive a `WARNING_THRESHOLD_REACHED` `SLAEvent` and an in-app `SLA_WARNING` notification.
- **BREACHED Detection:** Open disputes past `sla_due_at` receive a `BREACHED` `SLAEvent`, `CaseAction`, `AuditLog` (`SLA_BREACH_ESCALATED`), and supervisor `SLA_BREACH` notifications.
- **Idempotency:** Duplicate `WARNING_THRESHOLD_REACHED` and `BREACHED` events are prevented per dispute.
