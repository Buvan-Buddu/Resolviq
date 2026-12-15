import type { AnalystCaseQueueItem, AnalystSummary } from "@/types/analyst";

export type ApprovalStatus = "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED" | "EXPIRED";

export interface ApprovalRequestItem {
  id: string;
  approval_reference: string;
  dispute_id: string;
  case_reference: string | null;
  requested_by_id: string;
  requested_by_name: string | null;
  assigned_supervisor_id: string | null;
  approved_by_id: string | null;
  approved_by_name: string | null;
  approval_type: string;
  requested_amount: string;
  currency: string;
  status: ApprovalStatus;
  reason: string;
  decision_notes: string | null;
  decided_at: string | null;
  audit_reference: string | null;
  write_off_processed_at: string | null;
  write_off_ledger_id: string | null;
  write_off_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface EscalationEvent {
  id: string;
  dispute_id: string;
  case_reference: string;
  merchant_name: string;
  event_type: string;
  event_at: string;
  notes: string | null;
}

export interface TeamPerformance {
  total_resolved: number;
  total_closed: number;
  sla_breach_rate_percent: number;
}

export interface SupervisorOverview {
  pending_approvals_count: number;
  at_risk_count: number;
  breached_count: number;
  pending_approvals: ApprovalRequestItem[];
  approval_history: ApprovalRequestItem[];
  at_risk_cases: AnalystCaseQueueItem[];
  breached_cases: AnalystCaseQueueItem[];
  team_workload: AnalystSummary[];
  escalations: EscalationEvent[];
  performance: TeamPerformance;
}

export interface OperationsDashboard {
  total_disputes: number;
  open_disputes: number;
  closed_disputes: number;
  pending_approvals: number;
  at_risk_cases: number;
  breached_cases: number;
  average_resolution_hours: number | null;
  disputes_by_status: Array<{ status: string; count: number }>;
  disputes_by_reason_code: Array<{ reason_code: string; display_name: string; count: number }>;
  analyst_workload: AnalystSummary[];
  write_off_total: string;
  provisional_credit_total: string;
}
