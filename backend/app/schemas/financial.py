import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CreditLedgerEntryType, ProvisionalCreditStatus, ReasonCodeType

CreditEligibilityStatus = Literal[
    "NOT_ELIGIBLE",
    "ELIGIBLE",
    "REQUESTED",
    "POSTED",
    "REVERSED",
    "FAILED",
]


class CreditEligibilityResponse(BaseModel):
    dispute_id: uuid.UUID
    dispute_reference: str
    dispute_amount: Decimal
    currency: str
    reason_code: ReasonCodeType
    eligibility_status: CreditEligibilityStatus
    configured_threshold: Decimal | None
    explanation: str
    existing_credit_id: uuid.UUID | None = None
    existing_credit_status: ProvisionalCreditStatus | None = None


class ProvisionalCreditRequestCreate(BaseModel):
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=128)


class ProvisionalCreditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dispute_id: uuid.UUID
    reference_id: str
    idempotency_key: str
    amount: Decimal
    currency: str
    status: ProvisionalCreditStatus
    external_cms_ref: str | None
    reversal_reference: str | None
    attempt_count: int
    last_error: str | None
    requested_at: datetime
    posted_at: datetime | None
    reversed_at: datetime | None
    failed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class CreditLedgerEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dispute_id: uuid.UUID
    provisional_credit_id: uuid.UUID | None
    transaction_type: CreditLedgerEntryType
    amount: Decimal
    currency: str
    direction: str
    reference_id: str
    processing_reference: str | None
    idempotency_key: str
    metadata_json: dict[str, Any]
    created_at: datetime


class CreditHistoryResponse(BaseModel):
    credit: ProvisionalCreditResponse
    ledger_entries: list[CreditLedgerEntryResponse]


class ReconciliationMismatchItem(BaseModel):
    credit_id: uuid.UUID
    dispute_id: uuid.UUID
    issue_type: str
    details: str


class FinancialReconciliationResponse(BaseModel):
    checked_at: datetime
    total_credits_checked: int
    total_ledger_entries_checked: int
    consistent_count: int
    mismatch_count: int
    mismatches: list[ReconciliationMismatchItem]
