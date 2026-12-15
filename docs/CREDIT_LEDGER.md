# Append-Only Credit Ledger (`credit_ledgers`)

## Integrity Rules
- **Append-Only:** Posted `CreditLedger` entries are never updated or deleted.
- **Idempotency:** `idempotency_key` (`ledger-post:{credit_id}`, `ledger-rev:{credit_id}`) and `reference_id` are `UNIQUE` in PostgreSQL.
- **Entry Types:**
  - `PROVISIONAL_CREDIT_ISSUE` (`direction="CREDIT"`)
  - `PROVISIONAL_CREDIT_REVERSAL` (`direction="DEBIT"`)
- **Precision:** `NUMERIC(18, 2)` (`Decimal`), `amount > 0`, `char_length(currency) = 3`.
