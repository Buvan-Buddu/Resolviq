import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any, Protocol


class NetworkScenario(StrEnum):
    MERCHANT_ACCEPTS = "MERCHANT_ACCEPTS"
    MERCHANT_REPRESENTS = "MERCHANT_REPRESENTS"
    NO_RESPONSE = "NO_RESPONSE"
    NETWORK_REJECTS = "NETWORK_REJECTS"
    RECOVERABLE_FAILURE = "RECOVERABLE_FAILURE"
    CARDHOLDER_PREVAILS = "CARDHOLDER_PREVAILS"
    MERCHANT_PREVAILS = "MERCHANT_PREVAILS"


@dataclass(frozen=True)
class NetworkSubmissionResult:
    acknowledged: bool
    network_reference: str | None
    recoverable: bool = False
    error_code: str | None = None
    error_message: str | None = None
    response_payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SimulatedMerchantResponseData:
    response_type: str
    merchant_evidence_ref: str | None
    description: str


class CardNetworkAdapter(Protocol):
    """Interface for simulated card-network chargeback & pre-arbitration operations."""

    async def submit_chargeback(
        self,
        *,
        dispute_reference: str,
        reason_code: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> NetworkSubmissionResult: ...

    async def fetch_merchant_response(
        self,
        *,
        network_reference: str,
        scenario: NetworkScenario | None = None,
    ) -> SimulatedMerchantResponseData | None: ...

    async def submit_pre_arbitration(
        self,
        *,
        dispute_reference: str,
        original_network_ref: str,
        justification: str,
        idempotency_key: str,
    ) -> NetworkSubmissionResult: ...


class MockCardNetworkAdapter:
    """Configurable simulated card-network adapter for development and testing."""

    def __init__(self) -> None:
        self.default_scenario: NetworkScenario = NetworkScenario.MERCHANT_REPRESENTS
        self._submitted_keys: dict[str, str] = {}

    def reset(self) -> None:
        self.default_scenario = NetworkScenario.MERCHANT_REPRESENTS
        self._submitted_keys.clear()

    async def submit_chargeback(
        self,
        *,
        dispute_reference: str,
        reason_code: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> NetworkSubmissionResult:
        if idempotency_key in self._submitted_keys:
            return NetworkSubmissionResult(
                acknowledged=True,
                network_reference=self._submitted_keys[idempotency_key],
                response_payload={"duplicate": True, "dispute_reference": dispute_reference},
            )

        if self.default_scenario == NetworkScenario.RECOVERABLE_FAILURE:
            return NetworkSubmissionResult(
                acknowledged=False,
                network_reference=None,
                recoverable=True,
                error_code="NET_TIMEOUT",
                error_message="Simulated transient card network gateway timeout.",
                response_payload={"scenario": NetworkScenario.RECOVERABLE_FAILURE.value},
            )

        if self.default_scenario == NetworkScenario.NETWORK_REJECTS:
            return NetworkSubmissionResult(
                acknowledged=False,
                network_reference=None,
                recoverable=False,
                error_code="NET_INVALID_REASON",
                error_message="Simulated card network rejected chargeback submission.",
                response_payload={"scenario": NetworkScenario.NETWORK_REJECTS.value},
            )

        net_ref = f"NET-CB-{uuid.uuid4().hex[:10].upper()}"
        self._submitted_keys[idempotency_key] = net_ref
        return NetworkSubmissionResult(
            acknowledged=True,
            network_reference=net_ref,
            response_payload={
                "status": "ACKNOWLEDGED",
                "dispute_reference": dispute_reference,
                "reason_code": reason_code,
                "amount": f"{amount:.2f}",
                "currency": currency,
            },
        )

    async def fetch_merchant_response(
        self,
        *,
        network_reference: str,
        scenario: NetworkScenario | None = None,
    ) -> SimulatedMerchantResponseData | None:
        active = scenario or self.default_scenario
        if active == NetworkScenario.NO_RESPONSE:
            return SimulatedMerchantResponseData(
                response_type="NO_RESPONSE",
                merchant_evidence_ref=None,
                description="Merchant did not respond within the simulated representment window.",
            )
        if active == NetworkScenario.MERCHANT_ACCEPTS:
            return SimulatedMerchantResponseData(
                response_type="ACCEPT_LIABILITY",
                merchant_evidence_ref=None,
                description=f"Merchant accepted liability for {network_reference}.",
            )
        return SimulatedMerchantResponseData(
            response_type="REPRESENTMENT",
            merchant_evidence_ref=f"sim://merchant-evidence/{network_reference}/delivery-proof.pdf",
            description=f"Merchant submitted representment evidence for {network_reference}.",
        )

    async def submit_pre_arbitration(
        self,
        *,
        dispute_reference: str,
        original_network_ref: str,
        justification: str,
        idempotency_key: str,
    ) -> NetworkSubmissionResult:
        if idempotency_key in self._submitted_keys:
            return NetworkSubmissionResult(
                acknowledged=True,
                network_reference=self._submitted_keys[idempotency_key],
                response_payload={"duplicate": True},
            )

        if self.default_scenario == NetworkScenario.NETWORK_REJECTS:
            return NetworkSubmissionResult(
                acknowledged=False,
                network_reference=None,
                recoverable=False,
                error_code="NET_PREARB_REJECTED",
                error_message="Simulated network rejected pre-arbitration filing.",
            )

        outcome = (
            "MERCHANT_PREVAILS"
            if self.default_scenario == NetworkScenario.MERCHANT_PREVAILS
            else "CARDHOLDER_PREVAILS"
        )
        net_ref = f"NET-PA-{uuid.uuid4().hex[:10].upper()}"
        self._submitted_keys[idempotency_key] = net_ref
        return NetworkSubmissionResult(
            acknowledged=True,
            network_reference=net_ref,
            response_payload={
                "status": "ACCEPTED",
                "dispute_reference": dispute_reference,
                "original_network_ref": original_network_ref,
                "simulated_outcome": outcome,
                "justification_length": len(justification),
            },
        )


card_network_adapter = MockCardNetworkAdapter()
