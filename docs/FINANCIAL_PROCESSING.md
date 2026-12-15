# ResolvIQ Financial Processing Architecture

## Overview
Phase 5 introduces simulated banking financial workflows and card-network processing using `NUMERIC(18, 2)` (`Decimal`) precision, idempotency keys, append-only ledger entries, and decoupled external adapters.

```mermaid
flowchart LR
    D["DisputeCase"] --> PCE["Provisional Credit Engine"]
    PCE -->|idempotency_key| CMS["CardManagementAdapter (Mock)"]
    PCE -->|atomic commit| CL["CreditLedger (Append-Only)"]
    D --> NET["Chargeback & Pre-Arb Service"]
    NET -->|idempotency_key| CNA["CardNetworkAdapter (Mock)"]
    CNA --> MR["MerchantResponse"]
```

## Simulation & Scope Notice
- All financial postings use `MockCardManagementAdapter` (`app/integrations/card_management.py`). No real bank accounts or balances are modified.
- All chargeback/pre-arbitration calls use `MockCardNetworkAdapter` (`app/integrations/card_network.py`). No live card networks are connected.
- Above-threshold supervisor approval workflows are deferred to Phase 6.
