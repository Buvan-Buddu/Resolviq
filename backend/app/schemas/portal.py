import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    CardStatus,
    CardType,
    CaseActionType,
    DisputeStatus,
    ReasonCodeType,
    ResolutionOutcome,
    TransactionStatus,
)


class CardSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    cardholder_id: uuid.UUID
    masked_pan: str
    last_four: str
    card_type: CardType
    expiry_month: int
    expiry_year: int
    status: CardStatus
    created_at: datetime


class TransactionEligibilityResponse(BaseModel):
    transaction_id: uuid.UUID
    eligible: bool
    reason: str
    days_since_posting: int
    existing_open_dispute_id: str | None = None
    existing_case_reference: str | None = None


class TransactionListItemResponse(BaseModel):
    id: uuid.UUID
    card_id: uuid.UUID
    card_last_four: str
    external_tx_ref: str
    merchant_name: str
    merchant_category_code: str | None
    merchant_country: str | None
    amount: Decimal
    currency: str
    transaction_date: datetime
    posting_date: datetime
    status: TransactionStatus
    eligible: bool
    eligibility_reason: str
    days_since_posting: int


class PaginatedTransactionsResponse(BaseModel):
    items: list[TransactionListItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ReasonCodeDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: ReasonCodeType
    display_name: str
    description: str
    is_active: bool
    default_sla_days: int
    sla_duration_hours: int | None = None
    warning_threshold_hours: int | None = None
    evidence_requirements: list[dict[str, Any]]
    provisional_credit_eligible: bool
    provisional_credit_rules: dict[str, Any]


class InitialEvidenceUpload(BaseModel):
    evidence_type: str = Field(min_length=1, max_length=64)
    file_name: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    content_base64: str = Field(min_length=1)


class DisputeSubmitRequest(BaseModel):
    transaction_id: uuid.UUID
    reason_code_id: uuid.UUID
    dispute_amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    description: str = Field(min_length=10, max_length=4000)
    reason_details: dict[str, Any] = Field(default_factory=dict)
    initial_evidence: list[InitialEvidenceUpload] = Field(default_factory=list)


class EvidenceMetadataResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dispute_id: uuid.UUID
    file_name: str
    file_type: str
    evidence_type: str | None
    file_size_bytes: int
    uploaded_at: datetime


class DisputeActionTimelineItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action_type: CaseActionType
    previous_status: DisputeStatus | None
    new_status: DisputeStatus | None
    description: str
    created_at: datetime


class DisputeListItemResponse(BaseModel):
    id: uuid.UUID
    case_reference: str
    transaction_id: uuid.UUID
    merchant_name: str
    dispute_amount: Decimal
    currency: str
    reason_code: ReasonCodeType
    reason_display_name: str
    status: DisputeStatus
    resolution_outcome: ResolutionOutcome | None
    sla_started_at: datetime | None
    sla_due_at: datetime | None
    created_at: datetime


class DisputeDetailResponse(BaseModel):
    id: uuid.UUID
    case_reference: str
    cardholder_id: uuid.UUID
    transaction_id: uuid.UUID
    merchant_name: str
    transaction_amount: Decimal
    transaction_date: datetime
    posting_date: datetime
    card_last_four: str
    reason_code_id: uuid.UUID
    reason_code: ReasonCodeType
    reason_display_name: str
    provisional_credit_eligible: bool
    dispute_amount: Decimal
    currency: str
    description: str
    reason_details: dict[str, Any]
    status: DisputeStatus
    resolution_outcome: ResolutionOutcome | None
    sla_started_at: datetime | None
    sla_due_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    evidences: list[EvidenceMetadataResponse]
    timeline: list[DisputeActionTimelineItem]


class CardholderDashboardResponse(BaseModel):
    full_name: str
    total_cards: int
    total_recent_transactions: int
    eligible_transactions: int
    open_disputes: int
    resolved_disputes: int
    recent_transactions: list[TransactionListItemResponse]
    recent_disputes: list[DisputeListItemResponse]
