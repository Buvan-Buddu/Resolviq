import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import UUIDPrimaryKeyMixin
from app.models.enums import (
    MerchantResponseType,
    NetworkSubmissionStatus,
    NetworkSubmissionType,
)

if TYPE_CHECKING:
    from app.models.dispute import DisputeCase


class MerchantResponse(UUIDPrimaryKeyMixin, Base):
    """Represents a merchant's representment or liability response to a chargeback."""

    __tablename__ = "merchant_responses"

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    network_submission_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("network_submissions.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    response_type: Mapped[MerchantResponseType] = mapped_column(
        Enum(MerchantResponseType, name="merchant_response_type_enum"),
        nullable=False,
    )
    merchant_evidence_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_decision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    dispute: Mapped["DisputeCase"] = relationship(back_populates="merchant_responses")


class NetworkSubmission(UUIDPrimaryKeyMixin, Base):
    """Tracks simulated card-network chargeback and arbitration submissions."""

    __tablename__ = "network_submissions"

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    submission_type: Mapped[NetworkSubmissionType] = mapped_column(
        Enum(NetworkSubmissionType, name="network_submission_type_enum"),
        nullable=False,
    )
    network_reference: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    submission_status: Mapped[NetworkSubmissionStatus] = mapped_column(
        Enum(NetworkSubmissionStatus, name="network_submission_status_enum"),
        nullable=False,
        default=NetworkSubmissionStatus.PENDING,
        server_default=NetworkSubmissionStatus.PENDING.value,
        index=True,
    )
    justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    response_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    dispute: Mapped["DisputeCase"] = relationship(back_populates="network_submissions")
