# ResolvIQ Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned_to
    users ||--o| cardholders : owns
    cardholders ||--o{ cards : holds
    cards ||--o{ transactions : records
    cardholders ||--o{ dispute_cases : raises
    transactions ||--o{ dispute_cases : disputed_by
    reason_codes ||--o{ dispute_cases : categorizes
    reason_codes ||--|| sla_configs : configures
    users ||--o{ dispute_cases : assigned_analyst

    dispute_cases ||--o{ evidences : attaches
    dispute_cases ||--o{ case_notes : documents
    dispute_cases ||--o{ case_actions : tracks
    dispute_cases ||--o{ sla_events : logs
    sla_configs ||--o{ sla_events : triggers
    dispute_cases ||--o{ provisional_credits : issues
    provisional_credits ||--o{ credit_ledgers : posts
    dispute_cases ||--o{ credit_ledgers : records
    dispute_cases ||--o{ merchant_responses : receives
    dispute_cases ||--o{ network_submissions : submits
    dispute_cases ||--o{ approval_requests : requires
    dispute_cases ||--o{ notifications : notifies
    users ||--o{ notifications : receives
    users ||--o{ audit_logs : performs
```
