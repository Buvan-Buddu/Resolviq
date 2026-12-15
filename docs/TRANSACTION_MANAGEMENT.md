# ResolvIQ Transaction Management & Eligibility

## Endpoints (`/api/v1`)
- `GET /cards` — List cards belonging to the authenticated cardholder.
- `GET /cards/{card_id}` — Retrieve card details (403 if owned by another cardholder).
- `GET /transactions` — Paginated, sortable, filterable transaction list (`merchant`, `card_id`, `date_from`, `date_to`, `min_amount`, `max_amount`, `sort_by`, `sort_order`, `page`, `page_size`).
- `GET /transactions/{transaction_id}` — Single transaction detail with ownership check.
- `GET /transactions/{transaction_id}/dispute-eligibility` — Authoritative backend eligibility evaluation.

## 120-Day Eligibility Policy (`eligibility_service.py`)
Evaluated in UTC on the backend (frontend eligibility values are never trusted):
1. **No Existing Open Dispute (`BR02`)**: Rejects if an open dispute (`SUBMITTED`, `UNDER_REVIEW`, `INFO_REQUESTED`, `CHARGEBACK_RAISED`, `MERCHANT_RESPONDED`, `PRE_ARBITRATION`) already exists.
2. **Posted Status Only**: Only `POSTED` transactions are eligible; `PENDING`, `SETTLED`, `REVERSED`, or `DECLINED` transactions return `eligible=false` with a clear explanation.
3. **120-Day Window (`BR01`)**: `posting_date` must be within `DISPUTE_ELIGIBILITY_DAYS` (120 days) of current UTC time.
