# ResolvIQ — Reporting Module

## Supported Reports (10)
Implemented in `backend/app/services/reporting_service.py` and exposed under `/api/v1/reports` (protected by `Permission.REPORTS_READ_OPERATIONAL`):
1. `DISPUTE_SUMMARY` — Dispute Summary Report
2. `DISPUTE_LIFECYCLE` — Dispute Lifecycle Report
3. `SLA_COMPLIANCE` — SLA Compliance Report
4. `SLA_BREACH` — SLA Breach Report
5. `PROVISIONAL_CREDIT` — Provisional Credit Report
6. `WRITE_OFF` — Write-Off Report
7. `FINANCIAL_RECONCILIATION` — Financial Reconciliation Report
8. `ANALYST_PERFORMANCE` — Analyst Performance Report
9. `SUPERVISOR_APPROVAL` — Supervisor Approval Report
10. `AUDIT_ACTIVITY` — Audit Activity Report

## Endpoints
- `GET /reports/types` — List supported report types and titles.
- `GET /reports/{report_type}/preview` — Paginated preview supporting `start_date`, `end_date`, `status`, `reason_code_id`, `analyst_id`, `supervisor_id`, `financial_status`.
- `GET /reports/{report_type}/export` — Streamed CSV export using the exact same filter parameters as preview.
