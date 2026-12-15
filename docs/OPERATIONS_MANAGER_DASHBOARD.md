# Operations Manager Dashboard (`/operations`)

Accessible to `OPERATIONS_MANAGER` and `ADMINISTRATOR` (`Permission.METRICS_READ_ORG`):
- **Endpoint:** `GET /api/v1/operations/dashboard` with `date_from`, `date_to`, `status`, `reason_code`, and `analyst_id` filters.
- **Metrics:** Total/open/closed disputes, pending approvals, at-risk & breached counts, average resolution time (hours), status & reason-code Recharts breakdowns, analyst workload, and real PostgreSQL `write_off_total` and `provisional_credit_total` (`Decimal`).
