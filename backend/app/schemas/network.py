import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.integrations.card_network import NetworkScenario
from app.models.enums import (
    MerchantResponseType,
    NetworkSubmissionStatus,
    NetworkSubmissionType,
)


class ChargebackSubmitRequest(BaseModel):
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=128)


class NetworkSubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dispute_id: uuid.UUID
    submission_type: NetworkSubmissionType
    network_reference: str
    idempotency_key: str
    submission_status: NetworkSubmissionStatus
    justification: str | None
    request_payload: dict[str, Any]
    response_payload: dict[str, Any]
    attempt_count: int
    last_error: str | None
    submitted_at: datetime
    acknowledged_at: datetime | None


class SimulateMerchantResponseRequest(BaseModel):
    scenario: NetworkScenario | None = None


class MerchantResponseItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dispute_id: uuid.UUID
    network_submission_id: uuid.UUID | None
    response_type: MerchantResponseType
    merchant_evidence_ref: str | None
    description: str
    received_at: datetime
    reviewed_by_id: uuid.UUID | None
    reviewed_at: datetime | None
    review_decision: str | None
    review_notes: str | None


class MerchantResponseReviewRequest(BaseModel):
    decision: Literal["ACCEPT_MERCHANT", "CHALLENGE_PRE_ARB", "PARTIAL_SETTLE"]
    notes: str = Field(min_length=5, max_length=2000)


class PreArbitrationSubmitRequest(BaseModel):
    justification: str = Field(min_length=10, max_length=3000)
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=128)
