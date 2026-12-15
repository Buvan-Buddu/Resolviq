export type CreditEligibilityStatus =
  | "NOT_ELIGIBLE"
  | "ELIGIBLE"
  | "REQUESTED"
  | "POSTED"
  | "REVERSED"
  | "FAILED";

export type ProvisionalCreditStatus =
  | "REQUESTED"
  | "APPROVED"
  | "POSTED"
  | "REVERSED"
  | "REJECTED"
  | "FAILED";

export interface CreditEligibility {
  dispute_id: string;
  dispute_reference: string;
  dispute_amount: string;
  currency: string;
  reason_code: string;
  eligibility_status: CreditEligibilityStatus;
  configured_threshold: string | null;
  explanation: string;
  existing_credit_id: string | null;
  existing_credit_status: ProvisionalCreditStatus | null;
}

export interface ProvisionalCredit {
  id: string;
  dispute_id: string;
  reference_id: string;
  idempotency_key: string;
  amount: string;
  currency: string;
  status: ProvisionalCreditStatus;
  external_cms_ref: string | null;
  reversal_reference: string | null;
  attempt_count: number;
  last_error: string | null;
  requested_at: string;
  posted_at: string | null;
  reversed_at: string | null;
  failed_at: string | null;
}

export interface CreditLedgerEntry {
  id: string;
  dispute_id: string;
  provisional_credit_id: string | null;
  transaction_type: string;
  amount: string;
  currency: string;
  direction: string;
  reference_id: string;
  processing_reference: string | null;
  idempotency_key: string;
  created_at: string;
}

export interface CreditHistory {
  credit: ProvisionalCredit;
  ledger_entries: CreditLedgerEntry[];
}

export interface ReconciliationMismatch {
  credit_id: string;
  dispute_id: string;
  issue_type: string;
  details: string;
}

export interface FinancialReconciliation {
  checked_at: string;
  total_credits_checked: number;
  total_ledger_entries_checked: number;
  consistent_count: number;
  mismatch_count: number;
  mismatches: ReconciliationMismatch[];
}

export interface NetworkSubmission {
  id: string;
  dispute_id: string;
  submission_type: string;
  network_reference: string;
  idempotency_key: string;
  submission_status: string;
  justification: string | null;
  attempt_count: number;
  last_error: string | null;
  submitted_at: string;
  acknowledged_at: string | null;
}

export interface MerchantResponse {
  id: string;
  dispute_id: string;
  network_submission_id: string | null;
  response_type: string;
  merchant_evidence_ref: string | null;
  description: string;
  received_at: string;
  reviewed_by_id: string | null;
  reviewed_at: string | null;
  review_decision: string | null;
  review_notes: string | null;
}
