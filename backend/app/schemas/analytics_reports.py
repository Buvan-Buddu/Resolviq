from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class ReportType(StrEnum):
    DISPUTE_SUMMARY = "DISPUTE_SUMMARY"
    DISPUTE_LIFECYCLE = "DISPUTE_LIFECYCLE"
    SLA_COMPLIANCE = "SLA_COMPLIANCE"
    SLA_BREACH = "SLA_BREACH"
    PROVISIONAL_CREDIT = "PROVISIONAL_CREDIT"
    WRITE_OFF = "WRITE_OFF"
    FINANCIAL_RECONCILIATION = "FINANCIAL_RECONCILIATION"
    ANALYST_PERFORMANCE = "ANALYST_PERFORMANCE"
    SUPERVISOR_APPROVAL = "SUPERVISOR_APPROVAL"
    AUDIT_ACTIVITY = "AUDIT_ACTIVITY"


class KeyCountItem(BaseModel):
    key: str
    label: str
    count: int


class DateTrendItem(BaseModel):
    date: str
    count: int


class MerchantCountItem(BaseModel):
    merchant_name: str
    count: int
    total_amount: Decimal


class AnalystWorkloadItem(BaseModel):
    analyst_id: str
    analyst_name: str
    assigned_open_cases: int
    resolved_cases: int
    avg_handling_hours: float | None = None


class DisputeAnalyticsOut(BaseModel):
    total_disputes: int
    open_disputes: int
    resolved_disputes: int
    closed_disputes: int
    by_status: list[KeyCountItem]
    by_reason_code: list[KeyCountItem]
    by_date: list[DateTrendItem]
    top_merchants: list[MerchantCountItem]


class SLAAnalyticsOut(BaseModel):
    total_sla_cases: int
    on_track_cases: int
    at_risk_cases: int
    breached_cases: int
    sla_compliance_percentage: float
    avg_resolution_hours: float | None
    breach_trends: list[DateTrendItem]


class FinancialAnalyticsOut(BaseModel):
    credits_requested: int
    credits_posted: int
    credits_reversed: int
    credits_failed: int
    total_posted_amount: Decimal
    total_reversed_amount: Decimal
    total_write_off_amount: Decimal
    approved_write_offs: int
    rejected_write_offs: int
    reconciliation_mismatches: int


class WorkforceAnalyticsOut(BaseModel):
    analyst_workloads: list[AnalystWorkloadItem]
    total_reassignments: int


class AnalyticsOverviewOut(BaseModel):
    disputes: DisputeAnalyticsOut
    sla: SLAAnalyticsOut
    financial: FinancialAnalyticsOut
    workforce: WorkforceAnalyticsOut


class ReportPreviewResponse(BaseModel):
    report_type: ReportType
    title: str
    columns: list[str]
    rows: list[dict[str, Any]]
    total: int
    page: int
    page_size: int


class AuditLogOut(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    actor_email: str | None = None
    action: str
    entity_type: str
    entity_id: uuid.UUID
    before_data: dict[str, Any] | None = None
    after_data: dict[str, Any] | None = None
    request_metadata: dict[str, Any] | None = None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogOut]
    total: int
    page: int
    page_size: int
