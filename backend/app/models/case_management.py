import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import CaseActionType, DisputeStatus

if TYPE_CHECKING:
    from app.models.dispute import DisputeCase
    from app.models.user import User


class CaseNote(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Analyst or participant note attached to a dispute case."""

    __tablename__ = "case_notes"

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    dispute: Mapped["DisputeCase"] = relationship(back_populates="notes")
    author: Mapped["User"] = relationship(foreign_keys=[author_id])


class CaseAction(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Immutable timeline of state transitions and actions performed on a dispute case."""

    __tablename__ = "case_actions"

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    action_type: Mapped[CaseActionType] = mapped_column(
        Enum(CaseActionType, name="case_action_type_enum"),
        nullable=False,
    )
    previous_status: Mapped[DisputeStatus | None] = mapped_column(
        Enum(DisputeStatus, name="dispute_status_enum", create_type=False),
        nullable=True,
    )
    new_status: Mapped[DisputeStatus | None] = mapped_column(
        Enum(DisputeStatus, name="dispute_status_enum", create_type=False),
        nullable=True,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)

    dispute: Mapped["DisputeCase"] = relationship(back_populates="actions")
    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_id])


class InformationRequest(UUIDPrimaryKeyMixin, Base):
    """Analyst request for additional cardholder information and cardholder response."""

    __tablename__ = "information_requests"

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
    requested_items: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    request_message: Mapped[str] = mapped_column(Text, nullable=False)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )
    response_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    dispute: Mapped["DisputeCase"] = relationship()
    requested_by: Mapped["User"] = relationship(foreign_keys=[requested_by_id])
    responded_by: Mapped["User | None"] = relationship(foreign_keys=[responded_by_id])
