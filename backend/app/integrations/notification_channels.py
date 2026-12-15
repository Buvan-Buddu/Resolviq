"""Notification delivery channel adapters (In-App operational, Email/SMS simulated).

Email and SMS adapters are development/test mocks. No external email or SMS
provider is configured, and these adapters never claim real external delivery.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class ChannelDeliveryResult:
    """Outcome of a notification channel delivery attempt."""

    success: bool
    provider_reference: str | None = None
    recoverable: bool = False
    error_message: str | None = None
    simulated: bool = True


class RecoverableDeliveryError(Exception):
    """Raised when a transient delivery failure should be retried by Celery."""


class EmailDeliveryAdapter(ABC):
    """Abstract interface for email notification delivery."""

    @abstractmethod
    def send_email(
        self,
        *,
        recipient_email: str,
        subject: str,
        body: str,
        idempotency_key: str | None = None,
    ) -> ChannelDeliveryResult:
        """Send an email notification."""


class SMSDeliveryAdapter(ABC):
    """Abstract interface for SMS notification delivery."""

    @abstractmethod
    def send_sms(
        self,
        *,
        recipient_identifier: str,
        message: str,
        idempotency_key: str | None = None,
    ) -> ChannelDeliveryResult:
        """Send an SMS notification."""


class MockEmailDeliveryAdapter(EmailDeliveryAdapter):
    """Simulated email delivery adapter for local development and testing."""

    _fail_mode: str | None = None  # None | "recoverable" | "permanent"
    _sent_keys: dict[str, ChannelDeliveryResult] = {}

    def __init__(self, fail_mode: str | None = None) -> None:
        self._instance_fail_mode = fail_mode

    @classmethod
    def configure(cls, *, fail_mode: str | None = None) -> None:
        cls._fail_mode = fail_mode
        cls._sent_keys = {}

    def send_email(
        self,
        *,
        recipient_email: str,
        subject: str,
        body: str,
        idempotency_key: str | None = None,
    ) -> ChannelDeliveryResult:
        if idempotency_key and idempotency_key in self._sent_keys:
            return self._sent_keys[idempotency_key]

        mode = self._instance_fail_mode if self._instance_fail_mode is not None else self._fail_mode
        if mode == "recoverable":
            return ChannelDeliveryResult(
                success=False,
                recoverable=True,
                error_message="Simulated transient SMTP timeout",
                simulated=True,
            )
        if mode == "permanent":
            return ChannelDeliveryResult(
                success=False,
                recoverable=False,
                error_message="Simulated permanent email bounce",
                simulated=True,
            )

        res = ChannelDeliveryResult(
            success=True,
            provider_reference=f"mock-email-{uuid.uuid4().hex[:12]}",
            simulated=True,
        )
        if idempotency_key:
            self._sent_keys[idempotency_key] = res
        return res


class MockSMSDeliveryAdapter(SMSDeliveryAdapter):
    """Simulated SMS delivery adapter for local development and testing."""

    _fail_mode: str | None = None
    _sent_keys: dict[str, ChannelDeliveryResult] = {}

    def __init__(self, fail_mode: str | None = None) -> None:
        self._instance_fail_mode = fail_mode

    @classmethod
    def configure(cls, *, fail_mode: str | None = None) -> None:
        cls._fail_mode = fail_mode
        cls._sent_keys = {}

    def send_sms(
        self,
        *,
        recipient_identifier: str,
        message: str,
        idempotency_key: str | None = None,
    ) -> ChannelDeliveryResult:
        if idempotency_key and idempotency_key in self._sent_keys:
            return self._sent_keys[idempotency_key]

        mode = self._instance_fail_mode if self._instance_fail_mode is not None else self._fail_mode
        if mode == "recoverable":
            return ChannelDeliveryResult(
                success=False,
                recoverable=True,
                error_message="Simulated transient SMS gateway timeout",
                simulated=True,
            )
        if mode == "permanent":
            return ChannelDeliveryResult(
                success=False,
                recoverable=False,
                error_message="Simulated invalid SMS destination",
                simulated=True,
            )

        res = ChannelDeliveryResult(
            success=True,
            provider_reference=f"mock-sms-{uuid.uuid4().hex[:12]}",
            simulated=True,
        )
        if idempotency_key:
            self._sent_keys[idempotency_key] = res
        return res


def get_email_adapter() -> EmailDeliveryAdapter:
    return MockEmailDeliveryAdapter()


def get_sms_adapter() -> SMSDeliveryAdapter:
    return MockSMSDeliveryAdapter()
