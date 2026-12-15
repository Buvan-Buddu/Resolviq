# Credit Reversal Workflow (`POST /api/v1/credits/{credit_id}/reverse`)

1. Validates `dispute.resolution_outcome == MERCHANT_WON` (if `CARDHOLDER_WON`, reversal is rejected with `400` and credit is retained).
2. Validates `credit.status == POSTED` (if already `REVERSED`, returns idempotently).
3. Calls `CardManagementAdapter.reverse_provisional_credit` outside open DB transaction.
4. On success, marks `status = REVERSED`, records `reversal_reference` and `reversed_at`, inserts `PROVISIONAL_CREDIT_REVERSAL` ledger entry, `CaseAction`, `AuditLog`, and in-app `Notification`.
5. On recoverable failure, keeps `status = POSTED` so `resolviq.reverse_provisional_credit` can retry safely.
