import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import CreditLedgerEntryType, ProvisionalCreditStatus

if TYPE_CHECKING:
    from app.models.dispute import DisputeCase


class ProvisionalCredit(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks temporary credit issued to a cardholder during dispute investigation."""

    __tablename__ = "provisional_credits"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("char_length(currency) = 3", name="currency_iso_length"),
    )

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_cases.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    reference_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD", server_default="USD")
    status: Mapped[ProvisionalCreditStatus] = mapped_column(
        Enum(ProvisionalCreditStatus, name="provisional_credit_status_enum"),
        nullable=False,
        default=ProvisionalCreditStatus.REQUESTED,
        server_default=ProvisionalCreditStatus.REQUESTED.value,
        index=True,
    )
    external_cms_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reversal_reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    dispute: Mapped["DisputeCase"] = relationship(back_populates="provisional_credits")
    ledger_entries: Mapped[list["CreditLedger"]] = relationship(
        back_populates="provisional_credit",
        passive_deletes=True,
    )


class CreditLedger(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Immutable financial ledger entry for dispute-related credit postings and reversals."""

    __tablename__ = "credit_ledgers"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("char_length(currency) = 3", name="currency_iso_length"),
    )

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    provisional_credit_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("provisional_credits.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    transaction_type: Mapped[CreditLedgerEntryType] = mapped_column(
        Enum(CreditLedgerEntryType, name="credit_ledger_entry_type_enum"),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD", server_default="USD")
    direction: Mapped[str] = mapped_column(String(10), nullable=False, default="CREDIT", server_default="CREDIT")
    reference_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    processing_reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    dispute: Mapped["DisputeCase"] = relationship(back_populates="credit_ledgers")
    provisional_credit: Mapped["ProvisionalCredit | None"] = relationship(back_populates="ledger_entries")
