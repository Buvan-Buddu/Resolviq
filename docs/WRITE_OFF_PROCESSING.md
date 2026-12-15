# Write-Off Processing

## Rules
1. Approved write-offs (`POST /api/v1/approvals/{approval_id}/process-write-off`) execute **exactly once** using `SELECT ... FOR UPDATE` and ledger `idempotency_key = "write-off:{approval_id}"`.
2. `REJECTED`, `PENDING`, `CANCELLED`, or `EXPIRED` requests cannot be processed (`400 Bad Request`).
3. Every write-off creates an append-only `CreditLedger` entry (`CreditLedgerEntryType.WRITE_OFF`, `direction="DEBIT"`, `NUMERIC(18,2)`), updates `DisputeCase.resolution_outcome = WRITTEN_OFF`, sets `status = RESOLVED`, and records `CaseAction`, `AuditLog`, and in-app `Notification`.
4. Direct write-offs (`POST /api/v1/approvals/write-offs/direct`) are permitted only when `amount <= WRITE_OFF_APPROVAL_THRESHOLD`.
