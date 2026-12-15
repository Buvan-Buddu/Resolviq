# ResolvIQ — Audit Reporting

## Overview
Audit reporting (`backend/app/api/v1/audit.py` and `list_audit_logs` in `backend/app/services/reporting_service.py`) exposes read-only access to the immutable `audit_logs` table.

## Access Control
- Restricted to `DISPUTE_SUPERVISOR`, `OPERATIONS_MANAGER`, and `ADMINISTRATOR`.
- `CARDHOLDER` and `DISPUTE_ANALYST` receive `HTTP 403 Forbidden`.
- No update or delete endpoints exist for `audit_logs`.

## Endpoint
- `GET /api/v1/audit-logs` — Filterable by `start_date`, `end_date`, `actor_id`, `action`, `entity_type`, paginated (`page`, `page_size`), ordered newest-first.
