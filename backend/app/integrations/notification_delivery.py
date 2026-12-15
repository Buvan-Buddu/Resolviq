from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol


@dataclass(frozen=True)
class ResetDeliveryRecord:
    recipient_email: str
    reset_token: str
    expires_at: datetime
    dispatched_at: datetime


class PasswordResetDeliveryAdapter(Protocol):
    """Interface for delivering password-reset instructions."""

    async def send_password_reset(
        self,
        recipient_email: str,
        reset_token: str,
        expires_at: datetime,
    ) -> None: ...


class InMemoryDevResetDeliveryAdapter:
    """Safe development/test delivery adapter that stores dispatches in memory without logging tokens."""

    def __init__(self) -> None:
        self.sent_messages: list[ResetDeliveryRecord] = []

    async def send_password_reset(
        self,
        recipient_email: str,
        reset_token: str,
        expires_at: datetime,
    ) -> None:
        self.sent_messages.append(
            ResetDeliveryRecord(
                recipient_email=recipient_email,
                reset_token=reset_token,
                expires_at=expires_at,
                dispatched_at=datetime.now(timezone.utc),
            )
        )


reset_delivery_adapter = InMemoryDevResetDeliveryAdapter()
