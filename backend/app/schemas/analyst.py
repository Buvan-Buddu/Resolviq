import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    CaseActionType,
    DisputeStatus,
    ReasonCodeType,
    ResolutionOutcome,
)

SLAStatusType = Literal["ON_TRACK", "AT_RISK", "BREACHED", "NONE"]


class CaseTransitionAction(StrEnum):
    START_INVESTIGATION = "START_INVESTIGATION"
    RESUME_INVESTIGATION = "RESUME_INVESTIGATION"
    PREPARE_CHARGEBACK = "PREPARE_CHARGEBACK"
    RECORD_OUTCOME = "RECORD_OUTCOME"
    CLOSE_CASE = "CLOSE_CASE"


class SLAMetadataResponse(BaseModel):
    sla_started_at: datetime | None
    sla_due_at: datetime | None
    remaining_seconds: int | None
    sla_status: SLAStatusType
    warning_threshold_hours: int
    is_overdue: bool


class AnalystDashboardResponse(BaseModel):
    total_open_cases: int
    assigned_cases: int
    unassigned_cases: int
    awaiting_information_cases: int
    nearing_sla_breach_cases: int
    breached_cases: int
    resolved_today_cases: int
    average_case_age_hours: float | None


class AnalystSummaryResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    roles: list[str]
    active_cases_count: int
    breached_cases_count: int


class AnalystCaseQueueItem(BaseModel):
    id: uuid.UUID
    case_reference: str
    status: DisputeStatus
    reason_code: ReasonCodeType
    reason_display_name: str
    dispute_amount: Decimal
    currency: str
    merchant_name: str
    external_tx_ref: str
    cardholder_name: str
    assigned_analyst_id: uuid.UUID | None
    assigned_analyst_name: str | None
    created_at: datetime
    sla: SLAMetadataResponse


class PaginatedAnalystQueueResponse(BaseModel):
    items: list[AnalystCaseQueueItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class CaseAssignRequest(BaseModel):
    analyst_id: uuid.UUID
    reason: str | None = Field(default=None, max_length=500)


class CaseNoteCreate(BaseModel):
    content: str = Field(min_length=3, max_length=4000)


class CaseNoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dispute_id: uuid.UUID
    author_id: uuid.UUID
    author_name: str
    content: str
    is_internal: bool
    created_at: datetime


class CaseTransitionRequest(BaseModel):
    action: CaseTransitionAction
    resolution_outcome: ResolutionOutcome | None = None
    notes: str | None = Field(default=None, max_length=1000)


class InformationRequestCreate(BaseModel):
    requested_items: list[str] = Field(min_length=1)
    request_message: str = Field(min_length=5, max_length=2000)


class InformationRequestResponse(BaseModel):
    id: uuid.UUID
    dispute_id: uuid.UUID
    requested_by_id: uuid.UUID
    requested_by_name: str | None = None
    requested_items: list[str]
    request_message: str
    requested_at: datetime
    status: str
    response_message: str | None
    responded_at: datetime | None


class CardholderInfoResponseCreate(BaseModel):
    response_message: str = Field(min_length=3, max_length=4000)


class AnalystTimelineItem(BaseModel):
    id: uuid.UUID
    action_type: CaseActionType
    actor_id: uuid.UUID | None
    actor_name: str | None
    previous_status: DisputeStatus | None
    new_status: DisputeStatus | None
    description: str
    created_at: datetime


class AnalystEvidenceItem(BaseModel):
    id: uuid.UUID
    file_name: str
    file_type: str
    evidence_type: str | None
    file_size_bytes: int
    uploaded_at: datetime


class AnalystCaseDetailResponse(BaseModel):
    id: uuid.UUID
    case_reference: str
    status: DisputeStatus
    resolution_outcome: ResolutionOutcome | None
    reason_code: ReasonCodeType
    reason_display_name: str
    dispute_amount: Decimal
    currency: str
    description: str
    reason_details: dict
    created_at: datetime
    updated_at: datetime
    assigned_analyst_id: uuid.UUID | None
    assigned_analyst_name: str | None
    assigned_at: datetime | None
    sla: SLAMetadataResponse
    cardholder_id: uuid.UUID
    cardholder_name: str
    cardholder_email: str
    cardholder_customer_ref: str
    transaction_id: uuid.UUID
    external_tx_ref: str
    merchant_name: str
    transaction_amount: Decimal
    transaction_currency: str
    transaction_date: datetime
    posting_date: datetime
    masked_pan: str
    card_last_four: str
    evidences: list[AnalystEvidenceItem]
    internal_notes: list[CaseNoteResponse]
    information_requests: list[InformationRequestResponse]
    timeline: list[AnalystTimelineItem]
