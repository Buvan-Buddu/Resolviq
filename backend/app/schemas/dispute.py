import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DisputeStatus, ReasonCodeType, ResolutionOutcome


class ReasonCodeBase(BaseModel):
    code: ReasonCodeType
    display_name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1)
    is_active: bool = True
    default_sla_days: int = Field(gt=0)
    evidence_requirements: list[dict[str, Any]] = Field(default_factory=list)
    provisional_credit_eligible: bool = True
    provisional_credit_rules: dict[str, Any] = Field(default_factory=dict)


class ReasonCodeCreate(ReasonCodeBase):
    pass


class ReasonCodeUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    is_active: bool | None = None
    default_sla_days: int | None = Field(default=None, gt=0)
    evidence_requirements: list[dict[str, Any]] | None = None
    provisional_credit_eligible: bool | None = None
    provisional_credit_rules: dict[str, Any] | None = None


class ReasonCodeResponse(ReasonCodeBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class DisputeCaseCreate(BaseModel):
    cardholder_id: uuid.UUID
    transaction_id: uuid.UUID
    reason_code_id: uuid.UUID
    dispute_amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    description: str = Field(min_length=10, max_length=4000)


class DisputeCaseUpdate(BaseModel):
    assigned_analyst_id: uuid.UUID | None = None
    status: DisputeStatus | None = None
    resolution_outcome: ResolutionOutcome | None = None
    description: str | None = Field(default=None, min_length=10, max_length=4000)


class DisputeCaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_reference: str
    cardholder_id: uuid.UUID
    transaction_id: uuid.UUID
    reason_code_id: uuid.UUID
    assigned_analyst_id: uuid.UUID | None
    dispute_amount: Decimal
    currency: str
    description: str
    status: DisputeStatus
    resolution_outcome: ResolutionOutcome | None
    sla_started_at: datetime | None
    sla_due_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime
