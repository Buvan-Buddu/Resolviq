# ResolvIQ Database Design

## 1. Design Principles
- **Engine**: PostgreSQL 16 with SQLAlchemy 2 async ORM (`asyncpg`) and Alembic (`psycopg`) migrations.
- **Primary Keys**: UUIDv4 (`UUID(as_uuid=True)`) across all 20 tables.
- **Timestamps**: All timestamps use `TIMESTAMP WITH TIME ZONE` (`DateTime(timezone=True)`) stored in UTC (`BR07`).
- **Monetary Precision**: All monetary amounts use `NUMERIC(18, 2)` (`Decimal`), never floating-point types (`BR06`).
- **PCI-DSS Hygiene**: `cards` stores only `masked_pan` and `last_four` digits; full PAN and CVV are never stored (`BR08`).
- **Referential Integrity**: Foreign keys use `ON DELETE RESTRICT` across financial, dispute, and audit tables to preserve compliance history (`BR05`).

## 2. Entities & Tables (20 Tables)

| Domain | Table | Model | Key Constraints & Indexes |
| :--- | :--- | :--- | :--- |
| User Management | `users` | `User` | Unique `email` (`ix_users_email`) |
| User Management | `roles` | `Role` | Unique `code` (`role_code_enum`) |
| User Management | `user_roles` | `UserRole` | Unique `(user_id, role_id)`, FK `users.id`, `roles.id` |
| Card Management | `cardholders` | `Cardholder` | Unique `user_id`, unique `customer_ref` |
| Card Management | `cards` | `Card` | Check `char_length(last_four) = 4`, `expiry_month` 1..12 |
| Transactions | `transactions` | `Transaction` | Unique `external_tx_ref`, composite index `(card_id, posting_date)`, `amount > 0` |
| Disputes | `reason_codes` | `ReasonCode` | Unique `code`, JSONB `evidence_requirements` & `provisional_credit_rules` |
| Disputes | `dispute_cases` | `DisputeCase` | Unique `case_reference`, **partial unique index** `ix_dispute_cases_one_open_per_transaction` |
| Evidence | `evidences` | `Evidence` | External `storage_reference` only (no binaries), `file_size_bytes > 0` |
| Case Management | `case_notes` | `CaseNote` | FK `dispute_cases.id`, `users.id` |
| Case Management | `case_actions` | `CaseAction` | Immutable status transition & action log |
| SLA Management | `sla_configs` | `SLAConfig` | Unique `reason_code_id`, `warning_threshold_hours < sla_duration_hours` |
| SLA Management | `sla_events` | `SLAEvent` | FK `dispute_cases.id`, `sla_configs.id` |
| Financial | `provisional_credits` | `ProvisionalCredit` | `amount > 0`, `requested_at`, `posted_at`, `reversed_at` |
| Financial | `credit_ledgers` | `CreditLedger` | Unique `reference_id`, `amount > 0`, FK `dispute_cases.id` |
| Merchant & Network | `merchant_responses` | `MerchantResponse` | FK `dispute_cases.id` |
| Merchant & Network | `network_submissions` | `NetworkSubmission` | Unique `network_reference`, FK `dispute_cases.id` |
| Approvals | `approval_requests` | `ApprovalRequest` | FK `dispute_cases.id`, `requested_by_id`, `approved_by_id` |
| Notifications | `notifications` | `Notification` | FK `users.id`, optional FK `dispute_cases.id` |
| Security | `audit_logs` | `AuditLog` | JSONB `before_data`, `after_data`, `request_metadata` |

## 3. Business Rule Enforcement
- **BR01 (120-Day Eligibility)**: Enforced in the dispute intake service layer (Phase 2) against `transactions.posting_date`.
- **BR02 (Single Open Dispute per Transaction)**: Enforced at the PostgreSQL level via partial unique index `ix_dispute_cases_one_open_per_transaction` on `dispute_cases(transaction_id)` where `status IN ('SUBMITTED', 'UNDER_REVIEW', 'INFO_REQUESTED', 'CHARGEBACK_RAISED', 'MERCHANT_RESPONDED', 'PRE_ARBITRATION')`.
- **BR03–BR08**: Immutability of closed disputes, audit trails, `ON DELETE RESTRICT`, `NUMERIC(18,2)`, UTC timestamps, and zero raw PAN/CVV storage.
