# ResolvIQ — Analytics Engine

## Overview
The analytics engine (`backend/app/services/analytics_service.py`) executes server-side PostgreSQL aggregations across disputes, SLA deadlines, provisional credits, write-off approvals, reconciliation mismatches, and analyst workloads.

## Endpoints (`/api/v1/analytics`)
Protected by `Permission.METRICS_READ_ORG` (`OPERATIONS_MANAGER`, `ADMINISTRATOR`):
- `GET /analytics/overview` — Combined dispute, SLA, financial, and workforce metrics.
- `GET /analytics/disputes` — Total/open/resolved/closed counts, breakdown by status & reason code, daily trend, and top merchants.
- `GET /analytics/sla` — On-track, at-risk, breached counts, compliance percentage, average resolution hours, and breach trends.
- `GET /analytics/financial` — Provisional credit counts/totals, approved/rejected write-off totals, and reconciliation mismatch count (reusing `run_financial_reconciliation`).
- `GET /analytics/workforce` — Per-analyst open/resolved counts, average handling hours, and reassignment count.

## Timezone & Empty Dataset Handling
All date bounds are normalized to UTC (`timezone.utc`). Empty datasets return zero counts and `100.0%` SLA compliance / `null` average hours without errors.
