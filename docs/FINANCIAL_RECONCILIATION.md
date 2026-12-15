# Financial Reconciliation (`GET /api/v1/credits/reconciliation`)

Accessible to `OPERATIONS_MANAGER` and `ADMINISTRATOR` (`Permission.RECONCILIATION_READ`).

Compares `provisional_credits` against `credit_ledgers` and flags:
- `MISSING_POSTING_LEDGER`: `POSTED` credit without exactly 1 `PROVISIONAL_CREDIT_ISSUE` entry.
- `MISSING_REVERSAL_LEDGER`: `REVERSED` credit without both issue and reversal entries.
- `FAILED_CREDIT`: Credit in `FAILED` state.
- `AMOUNT_MISMATCH`: Ledger amount differs from credit amount.

Discrepancies are reported explicitly and never silently repaired.
