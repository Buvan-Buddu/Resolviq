import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CardStatus, CardType


class CardholderBase(BaseModel):
    customer_ref: str = Field(min_length=1, max_length=64)
    phone_number: str | None = Field(default=None, max_length=32)
    status: str = Field(default="ACTIVE", max_length=32)


class CardholderCreate(CardholderBase):
    user_id: uuid.UUID


class CardholderUpdate(BaseModel):
    phone_number: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=32)


class CardholderResponse(CardholderBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class CardBase(BaseModel):
    masked_pan: str = Field(min_length=4, max_length=19)
    last_four: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")
    card_type: CardType
    expiry_month: int = Field(ge=1, le=12)
    expiry_year: int = Field(ge=2000, le=2100)
    status: CardStatus = CardStatus.ACTIVE


class CardCreate(CardBase):
    cardholder_id: uuid.UUID


class CardUpdate(BaseModel):
    status: CardStatus | None = None
    expiry_month: int | None = Field(default=None, ge=1, le=12)
    expiry_year: int | None = Field(default=None, ge=2000, le=2100)


class CardResponse(CardBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    cardholder_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
