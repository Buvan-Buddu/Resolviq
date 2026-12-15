import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import SLAEventType
from app.schemas.analyst import AnalystCaseQueueItem, AnalystSummaryResponse
from app.schemas.approval import ApprovalRequestResponse


class EscalationEventItem(BaseModel):
    id: uuid.UUID
    dispute_id: uuid.UUID
    case_reference: str
    merchant_name: str
    event_type: SLAEventType
    event_at: datetime
    notes: str | None


class SupervisorEscalateRequest(BaseModel):
    notes: str = Field(min_length=5, max_length=1000)


class TeamPerformanceSummary(BaseModel):
    total_resolved: int
    total_closed: int
    sla_breach_rate_percent: float


class SupervisorOverviewResponse(BaseModel):
    pending_approvals_count: int
    at_risk_count: int
    breached_count: int
    pending_approvals: list[ApprovalRequestResponse]
    approval_history: list[ApprovalRequestResponse]
    at_risk_cases: list[AnalystCaseQueueItem]
    breached_cases: list[AnalystCaseQueueItem]
    team_workload: list[AnalystSummaryResponse]
    escalations: list[EscalationEventItem]
    performance: TeamPerformanceSummary


class StatusCountItem(BaseModel):
    status: str
    count: int


class ReasonCodeCountItem(BaseModel):
    reason_code: str
    display_name: str
    count: int


class OperationsDashboardResponse(BaseModel):
    total_disputes: int
    open_disputes: int
    closed_disputes: int
    pending_approvals: int
    at_risk_cases: int
    breached_cases: int
    average_resolution_hours: float | None
    disputes_by_status: list[StatusCountItem]
    disputes_by_reason_code: list[ReasonCodeCountItem]
    analyst_workload: list[AnalystSummaryResponse]
    write_off_total: Decimal
    provisional_credit_total: Decimal
