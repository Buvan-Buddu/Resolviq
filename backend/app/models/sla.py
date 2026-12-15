import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import SLAEventType

if TYPE_CHECKING:
    from app.models.dispute import DisputeCase, ReasonCode


class SLAConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """SLA duration and warning threshold configuration per dispute reason code."""

    __tablename__ = "sla_configs"
    __table_args__ = (
        CheckConstraint("sla_duration_hours > 0", name="sla_duration_positive"),
        CheckConstraint("warning_threshold_hours > 0", name="warning_threshold_positive"),
        CheckConstraint("warning_threshold_hours < sla_duration_hours", name="warning_before_sla_due"),
    )

    reason_code_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reason_codes.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    sla_duration_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    warning_threshold_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    reason_code: Mapped["ReasonCode"] = relationship(back_populates="sla_config")
    events: Mapped[list["SLAEvent"]] = relationship(back_populates="sla_config", passive_deletes=True)


class SLAEvent(UUIDPrimaryKeyMixin, Base):
    """Recorded SLA milestone or breach event for a dispute case."""

    __tablename__ = "sla_events"

    dispute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dispute_cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sla_config_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sla_configs.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[SLAEventType] = mapped_column(
        Enum(SLAEventType, name="sla_event_type_enum"),
        nullable=False,
        index=True,
    )
    event_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    dispute: Mapped["DisputeCase"] = relationship(back_populates="sla_events")
    sla_config: Mapped["SLAConfig"] = relationship(back_populates="events")
