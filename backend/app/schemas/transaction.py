import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TransactionStatus


class TransactionBase(BaseModel):
    external_tx_ref: str = Field(min_length=1, max_length=100)
    merchant_name: str = Field(min_length=1, max_length=255)
    merchant_category_code: str | None = Field(default=None, max_length=10)
    merchant_country: str | None = Field(default=None, max_length=3)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    transaction_date: datetime
    posting_date: datetime
    status: TransactionStatus = TransactionStatus.POSTED


class TransactionCreate(TransactionBase):
    card_id: uuid.UUID


class TransactionResponse(TransactionBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    card_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
