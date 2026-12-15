# Provisional Credit Engine

## Eligibility Rules (`GET /api/v1/credits/eligibility/{dispute_id}`)
1. **Single Credit per Dispute:** Enforced by unique constraint on `provisional_credits.dispute_id`.
2. **Active Dispute & Reason Eligibility:** Closed disputes and reason codes with `provisional_credit_eligible=False` return `NOT_ELIGIBLE`.
3. **Threshold Check:** `dispute_amount` must be strictly less than `configured_threshold` (`Decimal` comparison).
4. **Statuses:** `NOT_ELIGIBLE`, `ELIGIBLE`, `REQUESTED`, `POSTED`, `REVERSED`, `FAILED`.

## Processing & Reliability (`POST /api/v1/credits/{dispute_id}/request`, `POST /api/v1/credits/{credit_id}/process`)
- `request_provisional_credit` is idempotent via `idempotency_key` (`pc-req:{dispute_id}`).
- `process_provisional_credit` calls `CardManagementAdapter.post_provisional_credit` **outside** any open database row lock, then acquires `SELECT ... FOR UPDATE` to commit `POSTED` + `CreditLedger` atomically.
- Recoverable CMS errors return `503` and increment `attempt_count` without creating false ledger entries; permanent errors mark `status=FAILED`.
- Celery task `resolviq.process_provisional_credit` retries recoverable `503` errors with bounded exponential backoff (`max_retries=3`).
