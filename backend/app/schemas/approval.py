import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ApprovalStatus, ApprovalType


class WriteOffApprovalCreateRequest(BaseModel):
    dispute_id: uuid.UUID
    requested_amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    reason: str = Field(min_length=5, max_length=2000)
    assigned_supervisor_id: uuid.UUID | None = None


class ApprovalDecisionRequest(BaseModel):
    decision_notes: str = Field(min_length=5, max_length=2000)


class ApprovalRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    approval_reference: str
    dispute_id: uuid.UUID
    case_reference: str | None = None
    requested_by_id: uuid.UUID
    requested_by_name: str | None = None
    assigned_supervisor_id: uuid.UUID | None
    approved_by_id: uuid.UUID | None
    approved_by_name: str | None = None
    approval_type: ApprovalType
    requested_amount: Decimal
    currency: str
    status: ApprovalStatus
    reason: str
    decision_notes: str | None
    decided_at: datetime | None
    audit_reference: uuid.UUID | None
    write_off_processed_at: datetime | None
    write_off_ledger_id: uuid.UUID | None
    write_off_error: str | None
    created_at: datetime
    updated_at: datetime


class DirectWriteOffRequest(BaseModel):
    dispute_id: uuid.UUID
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    reason: str = Field(min_length=5, max_length=2000)
    approval_request_id: uuid.UUID | None = None
