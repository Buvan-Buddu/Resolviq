import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum, ForeignKey, SmallInteger, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import CardStatus, CardType

if TYPE_CHECKING:
    from app.models.dispute import DisputeCase
    from app.models.transaction import Transaction
    from app.models.user import User


class Cardholder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Banking customer profile linked to a user account."""

    __tablename__ = "cardholders"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
        index=True,
    )
    customer_ref: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE", server_default="ACTIVE")

    user: Mapped["User"] = relationship(back_populates="cardholder_profile")
    cards: Mapped[list["Card"]] = relationship(back_populates="cardholder", passive_deletes=True)
    disputes: Mapped[list["DisputeCase"]] = relationship(back_populates="cardholder", passive_deletes=True)


class Card(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Payment card metadata (stores masked PAN and last four digits only; never full PAN or CVV)."""

    __tablename__ = "cards"
    __table_args__ = (
        CheckConstraint("char_length(last_four) = 4", name="last_four_length"),
        CheckConstraint("expiry_month >= 1 AND expiry_month <= 12", name="expiry_month_range"),
        CheckConstraint("expiry_year >= 2000", name="expiry_year_min"),
    )

    cardholder_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cardholders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    masked_pan: Mapped[str] = mapped_column(String(19), nullable=False)
    last_four: Mapped[str] = mapped_column(String(4), nullable=False)
    card_type: Mapped[CardType] = mapped_column(
        Enum(CardType, name="card_type_enum"),
        nullable=False,
    )
    expiry_month: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    expiry_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[CardStatus] = mapped_column(
        Enum(CardStatus, name="card_status_enum"),
        nullable=False,
        default=CardStatus.ACTIVE,
        server_default=CardStatus.ACTIVE.value,
    )

    cardholder: Mapped["Cardholder"] = relationship(back_populates="cards")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="card", passive_deletes=True)
