import type { DisputeStatus, ReasonCodeType } from "@/types/portal";

export type SLAStatusType = "ON_TRACK" | "AT_RISK" | "BREACHED" | "NONE";

export type CaseTransitionAction =
  | "START_INVESTIGATION"
  | "RESUME_INVESTIGATION"
  | "PREPARE_CHARGEBACK"
  | "RECORD_OUTCOME"
  | "CLOSE_CASE";

export type ResolutionOutcome = "CARDHOLDER_WON" | "MERCHANT_WON" | "WRITTEN_OFF";

export interface SLAMetadata {
  sla_started_at: string | null;
  sla_due_at: string | null;
  remaining_seconds: number | null;
  sla_status: SLAStatusType;
  warning_threshold_hours: number;
  is_overdue: boolean;
}

export interface AnalystDashboard {
  total_open_cases: number;
  assigned_cases: number;
  unassigned_cases: number;
  awaiting_information_cases: number;
  nearing_sla_breach_cases: number;
  breached_cases: number;
  resolved_today_cases: number;
  average_case_age_hours: number | null;
}

export interface AnalystSummary {
  id: string;
  full_name: string;
  email: string;
  roles: string[];
  active_cases_count: number;
  breached_cases_count: number;
}

export interface AnalystCaseQueueItem {
  id: string;
  case_reference: string;
  status: DisputeStatus;
  reason_code: ReasonCodeType;
  reason_display_name: string;
  dispute_amount: string;
  currency: string;
  merchant_name: string;
  external_tx_ref: string;
  cardholder_name: string;
  assigned_analyst_id: string | null;
  assigned_analyst_name: string | null;
  created_at: string;
  sla: SLAMetadata;
}

export interface PaginatedAnalystQueue {
  items: AnalystCaseQueueItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CaseNote {
  id: string;
  dispute_id: string;
  author_id: string;
  author_name: string;
  content: string;
  is_internal: boolean;
  created_at: string;
}

export interface InformationRequestItem {
  id: string;
  dispute_id: string;
  requested_by_id: string;
  requested_by_name: string | null;
  requested_items: string[];
  request_message: string;
  requested_at: string;
  status: string;
  response_message: string | null;
  responded_at: string | null;
}

export interface AnalystTimelineItem {
  id: string;
  action_type: string;
  actor_id: string | null;
  actor_name: string | null;
  previous_status: DisputeStatus | null;
  new_status: DisputeStatus | null;
  description: string;
  created_at: string;
}

export interface AnalystEvidenceItem {
  id: string;
  file_name: string;
  file_type: string;
  evidence_type: string | null;
  file_size_bytes: number;
  uploaded_at: string;
}

export interface AnalystCaseDetail {
  id: string;
  case_reference: string;
  status: DisputeStatus;
  resolution_outcome: ResolutionOutcome | null;
  reason_code: ReasonCodeType;
  reason_display_name: string;
  dispute_amount: string;
  currency: string;
  description: string;
  reason_details: Record<string, string>;
  created_at: string;
  updated_at: string;
  assigned_analyst_id: string | null;
  assigned_analyst_name: string | null;
  assigned_at: string | null;
  sla: SLAMetadata;
  cardholder_id: string;
  cardholder_name: string;
  cardholder_email: string;
  cardholder_customer_ref: string;
  transaction_id: string;
  external_tx_ref: string;
  merchant_name: string;
  transaction_amount: string;
  transaction_currency: string;
  transaction_date: string;
  posting_date: string;
  masked_pan: string;
  card_last_four: string;
  evidences: AnalystEvidenceItem[];
  internal_notes: CaseNote[];
  information_requests: InformationRequestItem[];
  timeline: AnalystTimelineItem[];
}
