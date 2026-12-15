import uuid
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Protocol


class CMSFailureMode(StrEnum):
    NONE = "NONE"
    RECOVERABLE_FAILURE = "RECOVERABLE_FAILURE"
    PERMANENT_FAILURE = "PERMANENT_FAILURE"


@dataclass(frozen=True)
class CMSResponse:
    success: bool
    external_reference: str | None
    recoverable: bool = False
    error_code: str | None = None
    error_message: str | None = None
    duplicate: bool = False


class CardManagementAdapter(Protocol):
    """Interface for simulated or external Card Management System operations."""

    async def post_provisional_credit(
        self,
        *,
        dispute_reference: str,
        card_last_four: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> CMSResponse: ...

    async def reverse_provisional_credit(
        self,
        *,
        dispute_reference: str,
        original_cms_ref: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> CMSResponse: ...


class MockCardManagementAdapter:
    """Deterministic, configurable mock Card Management System for dev and tests."""

    def __init__(self) -> None:
        self.failure_mode: CMSFailureMode = CMSFailureMode.NONE
        self._processed_keys: dict[str, str] = {}
        self.recorded_operations: list[dict[str, str]] = []

    def reset(self) -> None:
        self.failure_mode = CMSFailureMode.NONE
        self._processed_keys.clear()
        self.recorded_operations.clear()

    async def post_provisional_credit(
        self,
        *,
        dispute_reference: str,
        card_last_four: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> CMSResponse:
        if idempotency_key in self._processed_keys:
            return CMSResponse(
                success=True,
                external_reference=self._processed_keys[idempotency_key],
                duplicate=True,
            )

        if self.failure_mode == CMSFailureMode.RECOVERABLE_FAILURE:
            return CMSResponse(
                success=False,
                external_reference=None,
                recoverable=True,
                error_code="CMS_TIMEOUT",
                error_message="Simulated transient Card Management System timeout.",
            )

        if self.failure_mode == CMSFailureMode.PERMANENT_FAILURE:
            return CMSResponse(
                success=False,
                external_reference=None,
                recoverable=False,
                error_code="CMS_ACCOUNT_CLOSED",
                error_message="Simulated permanent Card Management System rejection.",
            )

        ext_ref = f"CMS-CR-{uuid.uuid4().hex[:10].upper()}"
        self._processed_keys[idempotency_key] = ext_ref
        self.recorded_operations.append(
            {
                "operation": "POST_CREDIT",
                "dispute_reference": dispute_reference,
                "card_last_four": card_last_four,
                "amount": f"{amount:.2f}",
                "currency": currency,
                "external_reference": ext_ref,
                "idempotency_key": idempotency_key,
            }
        )
        return CMSResponse(success=True, external_reference=ext_ref)

    async def reverse_provisional_credit(
        self,
        *,
        dispute_reference: str,
        original_cms_ref: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> CMSResponse:
        if idempotency_key in self._processed_keys:
            return CMSResponse(
                success=True,
                external_reference=self._processed_keys[idempotency_key],
                duplicate=True,
            )

        if self.failure_mode == CMSFailureMode.RECOVERABLE_FAILURE:
            return CMSResponse(
                success=False,
                external_reference=None,
                recoverable=True,
                error_code="CMS_REV_TIMEOUT",
                error_message="Simulated transient reversal timeout.",
            )

        if self.failure_mode == CMSFailureMode.PERMANENT_FAILURE:
            return CMSResponse(
                success=False,
                external_reference=None,
                recoverable=False,
                error_code="CMS_REV_REJECTED",
                error_message="Simulated permanent reversal rejection.",
            )

        ext_ref = f"CMS-REV-{uuid.uuid4().hex[:10].upper()}"
        self._processed_keys[idempotency_key] = ext_ref
        self.recorded_operations.append(
            {
                "operation": "REVERSE_CREDIT",
                "dispute_reference": dispute_reference,
                "original_cms_ref": original_cms_ref,
                "amount": f"{amount:.2f}",
                "currency": currency,
                "external_reference": ext_ref,
                "idempotency_key": idempotency_key,
            }
        )
        return CMSResponse(success=True, external_reference=ext_ref)


card_management_adapter = MockCardManagementAdapter()
