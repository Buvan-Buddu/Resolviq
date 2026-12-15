# Chargeback & Pre-Arbitration Processing

## Chargeback Submission (`POST /api/v1/network/chargebacks/{dispute_id}/submit`)
- Requires `Permission.NETWORK_OPERATE`.
- Validates required evidence against `ReasonCode.evidence_requirements`.
- Enforces idempotency (`cb-init:{dispute_id}`).
- Transitions `DisputeCase.status` to `CHARGEBACK_RAISED` **only** after simulated network acknowledgement.

## Merchant Representment & Pre-Arbitration
- `GET /api/v1/network/merchant-responses` & `POST .../review` allow analysts to review representments.
- `POST /api/v1/network/disputes/{dispute_id}/pre-arbitration` requires `MERCHANT_RESPONDED` status, a `REPRESENTMENT` response, supporting evidence, and analyst justification.
