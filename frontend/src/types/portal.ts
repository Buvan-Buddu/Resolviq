export type CardType = "CREDIT" | "DEBIT" | "PREPAID" | "CORPORATE";
export type CardStatus = "ACTIVE" | "BLOCKED" | "EXPIRED" | "CANCELLED";
export type TransactionStatus = "PENDING" | "POSTED" | "SETTLED" | "REVERSED" | "DECLINED";
export type ReasonCodeType =
  | "FRAUD"
  | "DUPLICATE"
  | "GOODS_NOT_RECEIVED"
  | "DEFECTIVE_GOODS"
  | "INCORRECT_AMOUNT"
  | "CANCELLED_RECURRING";
export type DisputeStatus =
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "INFO_REQUESTED"
  | "CHARGEBACK_RAISED"
  | "MERCHANT_RESPONDED"
  | "PRE_ARBITRATION"
  | "RESOLVED"
  | "CLOSED";

export interface CardSummary {
  id: string;
  cardholder_id: string;
  masked_pan: string;
  last_four: string;
  card_type: CardType;
  expiry_month: number;
  expiry_year: number;
  status: CardStatus;
  created_at: string;
}

export interface TransactionItem {
  id: string;
  card_id: string;
  card_last_four: string;
  external_tx_ref: string;
  merchant_name: string;
  merchant_category_code: string | null;
  merchant_country: string | null;
  amount: string;
  currency: string;
  transaction_date: string;
  posting_date: string;
  status: TransactionStatus;
  eligible: boolean;
  eligibility_reason: string;
  days_since_posting: number;
}

export interface PaginatedTransactions {
  items: TransactionItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface TransactionEligibility {
  transaction_id: string;
  eligible: boolean;
  reason: string;
  days_since_posting: number;
  existing_open_dispute_id: string | null;
  existing_case_reference: string | null;
}

export interface EvidenceRequirement {
  type: string;
  required: boolean;
  label: string;
}

export interface ReasonCodeDetail {
  id: string;
  code: ReasonCodeType;
  display_name: string;
  description: string;
  is_active: boolean;
  default_sla_days: number;
  sla_duration_hours: number | null;
  warning_threshold_hours: number | null;
  evidence_requirements: EvidenceRequirement[];
  provisional_credit_eligible: boolean;
  provisional_credit_rules: Record<string, unknown>;
}

export interface EvidenceMetadata {
  id: string;
  dispute_id: string;
  file_name: string;
  file_type: string;
  evidence_type: string | null;
  file_size_bytes: number;
  uploaded_at: string;
}

export interface DisputeTimelineItem {
  id: string;
  action_type: string;
  previous_status: DisputeStatus | null;
  new_status: DisputeStatus | null;
  description: string;
  created_at: string;
}

export interface DisputeListItem {
  id: string;
  case_reference: string;
  transaction_id: string;
  merchant_name: string;
  dispute_amount: string;
  currency: string;
  reason_code: ReasonCodeType;
  reason_display_name: string;
  status: DisputeStatus;
  resolution_outcome: string | null;
  sla_started_at: string | null;
  sla_due_at: string | null;
  created_at: string;
}

export interface DisputeDetail {
  id: string;
  case_reference: string;
  cardholder_id: string;
  transaction_id: string;
  merchant_name: string;
  transaction_amount: string;
  transaction_date: string;
  posting_date: string;
  card_last_four: string;
  reason_code_id: string;
  reason_code: ReasonCodeType;
  reason_display_name: string;
  provisional_credit_eligible: boolean;
  dispute_amount: string;
  currency: string;
  description: string;
  reason_details: Record<string, string>;
  status: DisputeStatus;
  resolution_outcome: string | null;
  sla_started_at: string | null;
  sla_due_at: string | null;
  resolved_at: string | null;
  closed_at: string | null;
  created_at: string;
  updated_at: string;
  evidences: EvidenceMetadata[];
  timeline: DisputeTimelineItem[];
}

export interface CardholderDashboard {
  full_name: string;
  total_cards: number;
  total_recent_transactions: number;
  eligible_transactions: number;
  open_disputes: number;
  resolved_disputes: number;
  recent_transactions: TransactionItem[];
  recent_disputes: DisputeListItem[];
}

export interface InitialEvidencePayload {
  evidence_type: string;
  file_name: string;
  content_type: string;
  content_base64: string;
}

export interface DisputeSubmitPayload {
  transaction_id: string;
  reason_code_id: string;
  dispute_amount: string;
  description: string;
  reason_details: Record<string, string>;
  initial_evidence: InitialEvidencePayload[];
}
