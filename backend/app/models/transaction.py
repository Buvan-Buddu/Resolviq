import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import TransactionStatus

if TYPE_CHECKING:
    from app.models.card import Card
    from app.models.dispute import DisputeCase


class Transaction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Card transaction record eligible for dispute evaluation."""

    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("char_length(currency) = 3", name="currency_iso_length"),
        Index("ix_transactions_card_id_posting_date", "card_id", "posting_date"),
    )

    card_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cards.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    external_tx_ref: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    merchant_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    merchant_category_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    merchant_country: Mapped[str | None] = mapped_column(String(3), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD", server_default="USD")
    transaction_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    posting_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[TransactionStatus] = mapped_column(
        Enum(TransactionStatus, name="transaction_status_enum"),
        nullable=False,
        default=TransactionStatus.POSTED,
        server_default=TransactionStatus.POSTED.value,
        index=True,
    )

    card: Mapped["Card"] = relationship(back_populates="transactions")
    disputes: Mapped[list["DisputeCase"]] = relationship(back_populates="transaction", passive_deletes=True)
