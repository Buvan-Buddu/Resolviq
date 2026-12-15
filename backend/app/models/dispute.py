import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import DisputeStatus, ReasonCodeType, ResolutionOutcome

if TYPE_CHECKING:
    from app.models.approval import ApprovalRequest
    from app.models.card import Cardholder
    from app.models.case_management import CaseAction, CaseNote
    from app.models.evidence import Evidence
    from app.models.financial import CreditLedger, ProvisionalCredit
    from app.models.network import MerchantResponse, NetworkSubmission
    from app.models.sla import SLAConfig, SLAEvent
    from app.models.transaction import Transaction
    from app.models.user import User


class ReasonCode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable dispute reason code with SLA, evidence, and provisional credit rules."""

    __tablename__ = "reason_codes"
    __table_args__ = (CheckConstraint("default_sla_days > 0", name="default_sla_days_positive"),)

    code: Mapped[ReasonCodeType] = mapped_column(
        Enum(ReasonCodeType, name="reason_code_type_enum"),
        unique=True,
        nullable=False,
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    default_sla_days: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_requirements: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    provisional_credit_eligible: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    provisional_credit_rules: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    sla_config: Mapped["SLAConfig | None"] = relationship(
        back_populates="reason_code",
        uselist=False,
        passive_deletes=True,
    )
    disputes: Mapped[list["DisputeCase"]] = relationship(back_populates="reason_code", passive_deletes=True)


class DisputeCase(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Core dispute case entity tracking lifecycle, SLA deadlines, and resolution."""

    __tablename__ = "dispute_cases"
    __table_args__ = (
        CheckConstraint("dispute_amount > 0", name="dispute_amount_positive"),
        CheckConstraint("char_length(currency) = 3", name="currency_iso_length"),
        # BR02: Prevent more than one open dispute per transaction.
        Index(
            "ix_dispute_cases_one_open_per_transaction",
            "transaction_id",
            unique=True,
            postgresql_where=text(
                "status IN ('SUBMITTED', 'UNDER_REVIEW', 'INFO_REQUESTED', "
                "'CHARGEBACK_RAISED', 'MERCHANT_RESPONDED', 'PRE_ARBITRATION')"
            ),
        ),
    )

    case_reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    cardholder_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cardholders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reason_code_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reason_codes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_analyst_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    assigned_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dispute_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD", server_default="USD")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reason_details: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    status: Mapped[DisputeStatus] = mapped_column(
        Enum(DisputeStatus, name="dispute_status_enum"),
        nullable=False,
        default=DisputeStatus.SUBMITTED,
        server_default=DisputeStatus.SUBMITTED.value,
        index=True,
    )
    resolution_outcome: Mapped[ResolutionOutcome | None] = mapped_column(
        Enum(ResolutionOutcome, name="resolution_outcome_enum"),
        nullable=True,
    )
    sla_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    cardholder: Mapped["Cardholder"] = relationship(back_populates="disputes")
    transaction: Mapped["Transaction"] = relationship(back_populates="disputes")
    reason_code: Mapped["ReasonCode"] = relationship(back_populates="disputes")
    assigned_analyst: Mapped["User | None"] = relationship(foreign_keys=[assigned_analyst_id])
    evidences: Mapped[list["Evidence"]] = relationship(back_populates="dispute", passive_deletes=True)
    notes: Mapped[list["CaseNote"]] = relationship(back_populates="dispute", passive_deletes=True)
    actions: Mapped[list["CaseAction"]] = relationship(back_populates="dispute", passive_deletes=True)
    sla_events: Mapped[list["SLAEvent"]] = relationship(back_populates="dispute", passive_deletes=True)
    provisional_credits: Mapped[list["ProvisionalCredit"]] = relationship(
        back_populates="dispute", passive_deletes=True
    )
    credit_ledgers: Mapped[list["CreditLedger"]] = relationship(back_populates="dispute", passive_deletes=True)
    merchant_responses: Mapped[list["MerchantResponse"]] = relationship(
        back_populates="dispute", passive_deletes=True
    )
    network_submissions: Mapped[list["NetworkSubmission"]] = relationship(
        back_populates="dispute", passive_deletes=True
    )
    approval_requests: Mapped[list["ApprovalRequest"]] = relationship(
        back_populates="dispute", passive_deletes=True
    )
