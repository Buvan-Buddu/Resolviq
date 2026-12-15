# Supervisor Workspace (`/supervisor`)

Accessible to `DISPUTE_SUPERVISOR` and `ADMINISTRATOR`:
- **Overview (`GET /api/v1/supervisor/overview`):** Pending approval counts, at-risk/breached counts, resolved/closed metrics, and SLA breach rate.
- **Approvals:** Review pending write-off requests and approve/reject with mandatory justification (`ApprovalDecisionDialog`).
- **Workload & Reassignment:** View `AnalystWorkloadCard`s, `TeamPerformanceChart`, and reassign cases via `CaseAssignmentDialog`.
- **Escalations & History:** View `SLAEvent` escalation history and completed approval decisions.
