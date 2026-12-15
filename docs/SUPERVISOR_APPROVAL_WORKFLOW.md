# Supervisor Approval Workflow

## Business Rules
- Write-offs strictly above `WRITE_OFF_APPROVAL_THRESHOLD` (default `500.00`) require supervisor approval (`ApprovalRequest` with `ApprovalType.WRITE_OFF`).
- Analysts and supervisors cannot approve or reject their own requests (`403 Forbidden`).
- Only `DISPUTE_SUPERVISOR` or `ADMINISTRATOR` (`Permission.APPROVALS_REVIEW`) may approve or reject.
- Duplicate `PENDING` requests per `(dispute_id, approval_type)` are blocked by service validation and partial unique index `ix_approval_requests_one_pending_per_dispute`.
- Concurrent decisions use `SELECT ... FOR UPDATE`.

## APIs (`/api/v1/approvals`)
- `GET /approvals/threshold`
- `POST /approvals/write-offs`
- `GET /approvals`
- `GET /approvals/{approval_id}`
- `POST /approvals/{approval_id}/approve`
- `POST /approvals/{approval_id}/reject`
