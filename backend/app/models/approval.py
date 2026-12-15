import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ApprovalStatus, ApprovalType

if TYPE_CHECKING:
    from app.models.dispute import DisputeCase
    from app.models.user import User


class ApprovalRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Supervisor/manager approval request for high-risk dispute actions and write-offs."""

    __tablename__ = "approval_requests"
    __table_args__ = (
        CheckConstraint("requested_amount > 0", name="requested_amount_positive"),
        CheckConstraint("char_length(currency) = 3", name="currency_iso_length"),
        Index(
            "ix_approval_requests_one_pending_per_dispute",
            "dispute_id",
            "approval_type",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
    )

    approval_reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    dispute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    requested_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_supervisor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    approval_type: Mapped[ApprovalType] = mapped_column(
        Enum(ApprovalType, name="approval_type_enum"),
        nullable=False,
    )
    requested_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD", server_default="USD")
    status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, name="approval_status_enum"),
        nullable=False,
        default=ApprovalStatus.PENDING,
        server_default=ApprovalStatus.PENDING.value,
        index=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    audit_reference: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    write_off_processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    write_off_ledger_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("credit_ledgers.id", ondelete="RESTRICT"),
        nullable=True,
    )
    write_off_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    dispute: Mapped["DisputeCase"] = relationship(back_populates="approval_requests")
    requested_by: Mapped["User"] = relationship(foreign_keys=[requested_by_id])
    assigned_supervisor: Mapped["User | None"] = relationship(foreign_keys=[assigned_supervisor_id])
    approved_by: Mapped["User | None"] = relationship(foreign_keys=[approved_by_id])
