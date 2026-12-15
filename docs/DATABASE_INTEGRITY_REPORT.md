# ResolvIQ — Database & Financial Integrity Report

## 1. Alembic Migration History
All migrations apply cleanly in order with a single head (`fc3d1012464f`):
1. `0001_phase1_initial` — Core 20 tables, constraints, partial unique index `ix_dispute_cases_one_open_per_transaction`.
2. Phase 2–7 migrations (`auth_sessions`, `password_reset_tokens`, `information_requests`, `provisional_credits`/`credit_ledgers` updates, `approval_requests` write-off columns, `notifications` extensions + `notification_preferences`).
3. Both `resolviq_db` and `resolviq_test_db` are synchronized at `fc3d1012464f (head)`.

## 2. Financial & Data Integrity Controls
- **Monetary Precision**: All monetary columns use PostgreSQL `NUMERIC(18, 2)` and Python `Decimal`.
- **Single Open Dispute per Transaction (BR02)**: Enforced by partial unique index `ix_dispute_cases_one_open_per_transaction`.
- **Single Pending Approval per Dispute/Type**: Enforced by partial unique index `ix_approval_requests_one_pending_per_dispute`.
- **Provisional Credit & Reversal Idempotency**: Enforced via unique `idempotency_key`, `reference_id`, `SELECT ... FOR UPDATE`, and atomic ledger inserts (`CreditLedger` is append-only).
- **Audit Immutability**: `audit_logs` has no update/delete endpoints.
