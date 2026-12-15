# ResolvIQ Cardholder Portal

## Overview
The Cardholder Portal (`/cardholder/*`) provides authenticated cardholders with a banking interface to view registered cards, inspect posted transactions, verify 120-day dispute eligibility, submit guided disputes with evidence, and track case timelines.

## Routes & Pages
| Route | Page | Description |
| :--- | :--- | :--- |
| `/cardholder` | `CardholderDashboardPage` | Live metrics, recent transactions, recent disputes, quick action |
| `/cardholder/cards` | `CardsPage` | Registered masked cards (`CardDisplay`) |
| `/cardholder/cards/:cardId` | `CardDetailsPage` | Card metadata and link to card transactions |
| `/cardholder/transactions` | `TransactionsPage` | Search, filters, sorting, pagination, eligibility badges |
| `/cardholder/transactions/:transactionId` | `TransactionDetailsPage` | Full transaction details & eligibility explanation |
| `/cardholder/disputes/new` | `RaiseDisputePage` | 7-step guided dispute submission wizard |
| `/cardholder/disputes` | `MyDisputesPage` | Cardholder dispute list with SLA & status |
| `/cardholder/disputes/:disputeId` | `DisputeDetailsPage` | Case overview, evidence list, and action timeline |

## Security & Privacy
- All endpoints require `CARDHOLDER` permissions and enforce `cardholder_id` ownership on the backend.
- Internal analyst `CaseNote` records are never exposed to cardholders.
- Full PAN and CVV are never stored or returned.
