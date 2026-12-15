# ResolvIQ Guided Dispute Submission Flow

## 7-Step Guided Flow (`RaiseDisputePage.tsx`)
1. **Select Eligible Transaction** — Choose a `POSTED` transaction within 120 days without an open dispute.
2. **Select Reason Code** — Loaded dynamically from `GET /api/v1/reason-codes` (`FRAUD`, `DUPLICATE`, `GOODS_NOT_RECEIVED`, `DEFECTIVE_GOODS`, `INCORRECT_AMOUNT`, `CANCELLED_RECURRING`).
3. **Reason-Specific Questions** — Dynamic inputs (e.g., `expected_delivery_date` and `merchant_contact_date` for `GOODS_NOT_RECEIVED`; `agreed_amount` for `INCORRECT_AMOUNT`; `cancellation_date` for `CANCELLED_RECURRING`).
4. **Details & Evidence** — Dispute amount, description, and required evidence uploads per `ReasonCode.evidence_requirements`.
5. **Review** — Complete summary before confirmation.
6. **Submit** — Confirmation dialog -> `POST /api/v1/disputes` (atomic DB transaction + rate-limited).
7. **Confirmation** — Displays unique `DSP-YYYY-XXXXXXXX` case reference.

## Backend Atomic Creation (`dispute_service.py`)
Validates ownership, eligibility, active reason code, reason details, required evidence files, initializes `SUBMITTED` status + SLA timestamps (`sla_started_at`, `sla_due_at`), records `CaseAction` (`CREATED`), `SLAEvent` (`STARTED`), and `AuditLog` (`DISPUTE_SUBMITTED`). Concurrent duplicates are caught by the PostgreSQL partial unique index and return `HTTP 409` with `existing_case_reference`.
