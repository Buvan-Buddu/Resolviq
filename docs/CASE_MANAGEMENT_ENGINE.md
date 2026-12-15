# ResolvIQ Case Management Engine

## API Contracts (`/api/v1/analyst` & `/api/v1/cardholder`)
- `GET /analyst/dashboard` — Live open, assigned, unassigned, awaiting-info, at-risk, breached, and resolved-today metrics.
- `GET /analyst/cases` — Paginated queue defaulting to least SLA remaining (`sla_due_at ASC NULLS LAST`).
- `GET /analyst/cases/unassigned` — Unassigned open cases.
- `GET /analyst/team-workload` — Active analyst counts and breached case counts (`cases:read_team`).
- `GET /analyst/cases/{case_id}` — Full analyst investigation view (separate schema from cardholder view).
- `POST /analyst/cases/{case_id}/assign` — Concurrency-safe (`SELECT ... FOR UPDATE`) assignment of unassigned cases.
- `POST /analyst/cases/{case_id}/reassign` — Supervisor/Admin-only case reassignment.
- `POST /analyst/cases/{case_id}/notes` & `GET .../notes` — Internal-only analyst notes.
- `POST /analyst/cases/{case_id}/transition` — Validated state transition engine.
- `POST /analyst/cases/{case_id}/request-information` — Moves case to `INFO_REQUESTED` and creates `InformationRequest`.
- `POST /cardholder/disputes/{case_id}/information-response` & `GET .../information-requests` — Cardholder response flow returning case to `UNDER_REVIEW`.

## Atomicity & Audit Integrity
Every assignment, note, information request/response, and status transition atomically writes `CaseAction` and `AuditLog` records inside the same database transaction.
