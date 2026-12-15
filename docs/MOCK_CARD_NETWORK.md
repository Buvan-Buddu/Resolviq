# Mock Card Network (`app/integrations/card_network.py`)

`MockCardNetworkAdapter` implements `CardNetworkAdapter` with deterministic test scenarios:
- `MERCHANT_ACCEPTS` -> `ACCEPT_LIABILITY` (`DisputeStatus.RESOLVED` / `CARDHOLDER_WON`)
- `MERCHANT_REPRESENTS` -> `REPRESENTMENT` (`DisputeStatus.MERCHANT_RESPONDED`)
- `NO_RESPONSE` -> `NO_RESPONSE` (`DisputeStatus.RESOLVED` / `CARDHOLDER_WON`)
- `NETWORK_REJECTS` -> `400` (`NetworkSubmissionStatus.REJECTED`)
- `RECOVERABLE_FAILURE` -> `503` (safe retry)
- `CARDHOLDER_PREVAILS` / `MERCHANT_PREVAILS` -> simulated pre-arbitration outcomes.
