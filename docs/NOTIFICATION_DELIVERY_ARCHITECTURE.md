# ResolvIQ — Notification Delivery Architecture

## Channels & Operational Status
1. **In-App (`IN_APP`)** — **Operational locally**: persisted in PostgreSQL (`DELIVERED` / `READ`) and surfaced in the UI Notification Bell and Notification Center.
2. **Email (`EMAIL`)** — **Simulated (`MockEmailDeliveryAdapter`)**: development/test mock adapter in `backend/app/integrations/notification_channels.py`. No external SMTP/email provider is configured.
3. **SMS (`SMS`)** — **Simulated (`MockSMSDeliveryAdapter`)**: development/test mock adapter. No external SMS gateway is configured.

## Asynchronous Execution & Retries
- Celery task: `resolviq.deliver_notification` (`backend/app/tasks/notification_tasks.py`).
- Transient adapter failures raise `RecoverableDeliveryError`, triggering Celery exponential backoff retries (`max_retries=3`, `retry_backoff=True`, `acks_late=True`).
- Permanent adapter failures record `last_error` and set `delivery_status = FAILED` without marking the delivery successful.
- Already delivered/sent/read notifications are treated as idempotent no-ops.
