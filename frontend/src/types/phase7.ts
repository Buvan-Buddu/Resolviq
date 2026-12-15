export type NotificationCategory =
  | "DISPUTE"
  | "FINANCIAL"
  | "SLA"
  | "APPROVAL"
  | "SECURITY"
  | "SYSTEM";

export interface NotificationItem {
  id: string;
  recipient_id: string;
  dispute_id: string | null;
  notification_type: string;
  category: NotificationCategory;
  channel: "IN_APP" | "EMAIL" | "SMS";
  title: string;
  message: string;
  action_url: string | null;
  delivery_status: "PENDING" | "SENT" | "DELIVERED" | "FAILED" | "READ";
  delivery_attempts: number;
  last_error: string | null;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
  page: number;
  page_size: number;
}

export interface NotificationPreference {
  user_id: string;
  in_app_enabled: boolean;
  email_enabled: boolean;
  sms_enabled: boolean;
  category_preferences: Record<string, boolean>;
  protected_categories: string[];
}

export interface KeyCountItem {
  key: string;
  label: string;
  count: number;
}

export interface DateTrendItem {
  date: string;
  count: number;
}

export interface MerchantCountItem {
  merchant_name: string;
  count: number;
  total_amount: string;
}

export interface AnalystWorkloadItem {
  analyst_id: string;
  analyst_name: string;
  assigned_open_cases: number;
  resolved_cases: number;
  avg_handling_hours: number | null;
}

export interface AnalyticsOverview {
  disputes: {
    total_disputes: number;
    open_disputes: number;
    resolved_disputes: number;
    closed_disputes: number;
    by_status: KeyCountItem[];
    by_reason_code: KeyCountItem[];
    by_date: DateTrendItem[];
    top_merchants: MerchantCountItem[];
  };
  sla: {
    total_sla_cases: number;
    on_track_cases: number;
    at_risk_cases: number;
    breached_cases: number;
    sla_compliance_percentage: number;
    avg_resolution_hours: number | null;
    breach_trends: DateTrendItem[];
  };
  financial: {
    credits_requested: number;
    credits_posted: number;
    credits_reversed: number;
    credits_failed: number;
    total_posted_amount: string;
    total_reversed_amount: string;
    total_write_off_amount: string;
    approved_write_offs: number;
    rejected_write_offs: number;
    reconciliation_mismatches: number;
  };
  workforce: {
    analyst_workloads: AnalystWorkloadItem[];
    total_reassignments: number;
  };
}

export interface ReportTypeItem {
  type: string;
  title: string;
}

export interface ReportPreviewResponse {
  report_type: string;
  title: string;
  columns: string[];
  rows: Record<string, string | number | null>[];
  total: number;
  page: number;
  page_size: number;
}

export interface AuditLogItem {
  id: string;
  actor_id: string | null;
  actor_email: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  before_data: Record<string, unknown> | null;
  after_data: Record<string, unknown> | null;
  request_metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogItem[];
  total: number;
  page: number;
  page_size: number;
}
