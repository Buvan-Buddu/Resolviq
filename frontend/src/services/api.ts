import { env } from "@/config/env";
import type {
  AuthenticatedUser,
  ChangePasswordPayload,
  LoginPayload,
  RegisterPayload,
  TokenResponse,
} from "@/types/auth";
import type {
  CardSummary,
  CardholderDashboard,
  DisputeDetail,
  DisputeListItem,
  DisputeSubmitPayload,
  DisputeTimelineItem,
  EvidenceMetadata,
  PaginatedTransactions,
  ReasonCodeDetail,
  TransactionEligibility,
  TransactionItem,
} from "@/types/portal";
import type {
  AnalystCaseDetail,
  AnalystCaseQueueItem,
  AnalystDashboard,
  AnalystSummary,
  CaseNote,
  CaseTransitionAction,
  InformationRequestItem,
  PaginatedAnalystQueue,
  ResolutionOutcome,
} from "@/types/analyst";
import type {
  CreditEligibility,
  CreditHistory,
  CreditLedgerEntry,
  FinancialReconciliation,
  MerchantResponse,
  NetworkSubmission,
  ProvisionalCredit,
} from "@/types/financial";
import type {
  ApprovalRequestItem,
  OperationsDashboard,
  SupervisorOverview,
} from "@/types/operations";
import type {
  AnalyticsOverview,
  AuditLogListResponse,
  NotificationItem,
  NotificationListResponse,
  NotificationPreference,
  ReportPreviewResponse,
  ReportTypeItem,
} from "@/types/phase7";

export interface DependencyStatus {
  database: "connected" | "unavailable";
  redis: "connected" | "unavailable";
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  dependencies: DependencyStatus;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

let inMemoryAccessToken: string | null = null;
let onSessionExpiredHandler: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
}

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

export function setSessionExpiredHandler(handler: (() => void) | null): void {
  onSessionExpiredHandler = handler;
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: string | Array<{ msg?: string }> };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail[0]?.msg) return body.detail[0].msg;
  } catch {
    // ignore JSON parse errors
  }
  return `Request failed (${response.status})`;
}

async function request<T>(
  path: string,
  init?: RequestInit,
  options?: { retryOnUnauthorized?: boolean },
): Promise<T> {
  const url = `${env.apiBaseUrl}${path}`;
  const headers = new Headers(init?.headers);
  if (!headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (inMemoryAccessToken) {
    headers.set("Authorization", `Bearer ${inMemoryAccessToken}`);
  }

  const response = await fetch(url, {
    ...init,
    headers,
    credentials: "include",
  });

  if (
    response.status === 401 &&
    options?.retryOnUnauthorized !== false &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/refresh")
  ) {
    try {
      const refreshed = await refreshSessionRequest();
      setAccessToken(refreshed.access_token);
      headers.set("Authorization", `Bearer ${refreshed.access_token}`);
      const retryResp = await fetch(url, { ...init, headers, credentials: "include" });
      if (retryResp.ok) {
        return (await retryResp.json()) as T;
      }
    } catch {
      setAccessToken(null);
      onSessionExpiredHandler?.();
      throw new ApiError(401, "Your session has expired. Please sign in again.");
    }
  }

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(response.status, message);
  }

  return (await response.json()) as T;
}

async function refreshSessionRequest(): Promise<TokenResponse> {
  const response = await fetch(`${env.apiBaseUrl}/auth/refresh`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
  });
  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(response.status, message);
  }
  return (await response.json()) as TokenResponse;
}

export const apiClient = {
  getHealth: () => request<HealthResponse>("/health", undefined, { retryOnUnauthorized: false }),

  register: (payload: RegisterPayload) =>
    request<AuthenticatedUser>(
      "/auth/register",
      { method: "POST", body: JSON.stringify(payload) },
      { retryOnUnauthorized: false },
    ),

  login: (payload: LoginPayload) =>
    request<TokenResponse>(
      "/auth/login",
      { method: "POST", body: JSON.stringify(payload) },
      { retryOnUnauthorized: false },
    ),

  refresh: refreshSessionRequest,

  logout: () =>
    request<{ message: string }>("/auth/logout", { method: "POST" }, { retryOnUnauthorized: false }),

  forgotPassword: (email: string) =>
    request<{ message: string }>(
      "/auth/forgot-password",
      { method: "POST", body: JSON.stringify({ email }) },
      { retryOnUnauthorized: false },
    ),

  resetPassword: (token: string, newPassword: string) =>
    request<{ message: string }>(
      "/auth/reset-password",
      { method: "POST", body: JSON.stringify({ token, new_password: newPassword }) },
      { retryOnUnauthorized: false },
    ),

  getMe: () => request<AuthenticatedUser>("/auth/me"),

  updateProfile: (fullName: string) =>
    request<AuthenticatedUser>("/users/me", {
      method: "PATCH",
      body: JSON.stringify({ full_name: fullName }),
    }),

  changePassword: (payload: ChangePasswordPayload) =>
    request<{ message: string }>("/auth/change-password", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Phase 3: Cardholder Portal
  getCardholderDashboard: () => request<CardholderDashboard>("/cardholder/dashboard"),

  listCards: () => request<CardSummary[]>("/cards"),
  getCard: (cardId: string) => request<CardSummary>(`/cards/${cardId}`),

  listTransactions: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, val]) => {
      if (val !== undefined && val !== "") qs.set(key, String(val));
    });
    const query = qs.toString();
    return request<PaginatedTransactions>(`/transactions${query ? `?${query}` : ""}`);
  },
  getTransaction: (transactionId: string) =>
    request<TransactionItem>(`/transactions/${transactionId}`),
  getTransactionEligibility: (transactionId: string) =>
    request<TransactionEligibility>(`/transactions/${transactionId}/dispute-eligibility`),

  listReasonCodes: () => request<ReasonCodeDetail[]>("/reason-codes"),
  getReasonCode: (reasonCodeId: string) =>
    request<ReasonCodeDetail>(`/reason-codes/${reasonCodeId}`),

  submitDispute: (payload: DisputeSubmitPayload) =>
    request<DisputeDetail>("/disputes", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listDisputes: () => request<DisputeListItem[]>("/disputes"),
  getDispute: (disputeId: string) => request<DisputeDetail>(`/disputes/${disputeId}`),
  getDisputeTimeline: (disputeId: string) =>
    request<DisputeTimelineItem[]>(`/disputes/${disputeId}/timeline`),

  uploadEvidence: async (
    disputeId: string,
    file: File,
    evidenceType?: string,
  ): Promise<EvidenceMetadata> => {
    const formData = new FormData();
    formData.append("file", file);
    if (evidenceType) formData.append("evidence_type", evidenceType);
    const headers = new Headers();
    if (inMemoryAccessToken) {
      headers.set("Authorization", `Bearer ${inMemoryAccessToken}`);
    }
    const resp = await fetch(`${env.apiBaseUrl}/disputes/${disputeId}/evidence`, {
      method: "POST",
      headers,
      body: formData,
      credentials: "include",
    });
    if (!resp.ok) {
      throw new ApiError(resp.status, await parseErrorMessage(resp));
    }
    return (await resp.json()) as EvidenceMetadata;
  },
  deleteEvidence: (disputeId: string, evidenceId: string) =>
    request<{ message: string }>(`/disputes/${disputeId}/evidence/${evidenceId}`, {
      method: "DELETE",
    }),

  // Phase 4: Analyst & Supervisor Workspace
  getAnalystDashboard: (analystId?: string) =>
    request<AnalystDashboard>(
      `/analyst/dashboard${analystId ? `?analyst_id=${encodeURIComponent(analystId)}` : ""}`,
    ),

  getTeamWorkload: () => request<AnalystSummary[]>("/analyst/team-workload"),

  listUnassignedCases: () => request<AnalystCaseQueueItem[]>("/analyst/cases/unassigned"),

  listAnalystCases: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, val]) => {
      if (val !== undefined && val !== "") qs.set(key, String(val));
    });
    const query = qs.toString();
    return request<PaginatedAnalystQueue>(`/analyst/cases${query ? `?${query}` : ""}`);
  },

  getAnalystCaseDetail: (caseId: string) =>
    request<AnalystCaseDetail>(`/analyst/cases/${caseId}`),

  assignCase: (caseId: string, analystId: string, reason?: string) =>
    request<AnalystCaseDetail>(`/analyst/cases/${caseId}/assign`, {
      method: "POST",
      body: JSON.stringify({ analyst_id: analystId, reason }),
    }),

  reassignCase: (caseId: string, analystId: string, reason?: string) =>
    request<AnalystCaseDetail>(`/analyst/cases/${caseId}/reassign`, {
      method: "POST",
      body: JSON.stringify({ analyst_id: analystId, reason }),
    }),

  addInternalNote: (caseId: string, content: string) =>
    request<CaseNote>(`/analyst/cases/${caseId}/notes`, {
      method: "POST",
      body: JSON.stringify({ content }),
    }),

  transitionCase: (
    caseId: string,
    action: CaseTransitionAction,
    resolutionOutcome?: ResolutionOutcome,
    notes?: string,
  ) =>
    request<AnalystCaseDetail>(`/analyst/cases/${caseId}/transition`, {
      method: "POST",
      body: JSON.stringify({
        action,
        resolution_outcome: resolutionOutcome,
        notes,
      }),
    }),

  requestAdditionalInfo: (caseId: string, requestedItems: string[], requestMessage: string) =>
    request<InformationRequestItem>(`/analyst/cases/${caseId}/request-information`, {
      method: "POST",
      body: JSON.stringify({
        requested_items: requestedItems,
        request_message: requestMessage,
      }),
    }),

  // Phase 5: Financial & Simulated Network
  getCreditEligibility: (disputeId: string) =>
    request<CreditEligibility>(`/credits/eligibility/${disputeId}`),
  getDisputeCredit: (disputeId: string) =>
    request<ProvisionalCredit | null>(`/credits/${disputeId}`),
  requestProvisionalCredit: (disputeId: string) =>
    request<ProvisionalCredit>(`/credits/${disputeId}/request`, { method: "POST" }),
  processProvisionalCredit: (creditId: string) =>
    request<ProvisionalCredit>(`/credits/${creditId}/process`, { method: "POST" }),
  reverseProvisionalCredit: (creditId: string) =>
    request<ProvisionalCredit>(`/credits/${creditId}/reverse`, { method: "POST" }),
  getCreditHistory: (creditId: string) =>
    request<CreditHistory>(`/credits/${creditId}/history`),
  listCreditLedger: () => request<CreditLedgerEntry[]>("/credits/ledger"),
  getFinancialReconciliation: () =>
    request<FinancialReconciliation>("/credits/reconciliation"),

  submitChargeback: (disputeId: string) =>
    request<NetworkSubmission>(`/network/chargebacks/${disputeId}/submit`, {
      method: "POST",
    }),
  listNetworkSubmissions: (disputeId?: string) =>
    request<NetworkSubmission[]>(
      `/network/submissions${disputeId ? `?dispute_id=${disputeId}` : ""}`,
    ),
  simulateMerchantResponse: (disputeId: string, scenario?: string) =>
    request<MerchantResponse>(`/network/chargebacks/${disputeId}/simulate-merchant-response`, {
      method: "POST",
      body: JSON.stringify({ scenario }),
    }),
  listMerchantResponses: (disputeId?: string) =>
    request<MerchantResponse[]>(
      `/network/merchant-responses${disputeId ? `?dispute_id=${disputeId}` : ""}`,
    ),
  reviewMerchantResponse: (responseId: string, decision: string, notes: string) =>
    request<MerchantResponse>(`/network/merchant-responses/${responseId}/review`, {
      method: "POST",
      body: JSON.stringify({ decision, notes }),
    }),
  submitPreArbitration: (disputeId: string, justification: string) =>
    request<NetworkSubmission>(`/network/disputes/${disputeId}/pre-arbitration`, {
      method: "POST",
      body: JSON.stringify({ justification }),
    }),

  // Phase 6: Approvals, Write-Offs, Supervisor & Operations
  getWriteOffThreshold: () =>
    request<{ write_off_approval_threshold: string }>("/approvals/threshold"),
  createWriteOffApproval: (
    disputeId: string,
    requestedAmount: string,
    reason: string,
    assignedSupervisorId?: string,
  ) =>
    request<ApprovalRequestItem>("/approvals/write-offs", {
      method: "POST",
      body: JSON.stringify({
        dispute_id: disputeId,
        requested_amount: requestedAmount,
        reason,
        assigned_supervisor_id: assignedSupervisorId,
      }),
    }),
  listApprovals: (status?: string) =>
    request<ApprovalRequestItem[]>(`/approvals${status ? `?status=${status}` : ""}`),
  approveRequest: (approvalId: string, decisionNotes: string) =>
    request<ApprovalRequestItem>(`/approvals/${approvalId}/approve`, {
      method: "POST",
      body: JSON.stringify({ decision_notes: decisionNotes }),
    }),
  rejectRequest: (approvalId: string, decisionNotes: string) =>
    request<ApprovalRequestItem>(`/approvals/${approvalId}/reject`, {
      method: "POST",
      body: JSON.stringify({ decision_notes: decisionNotes }),
    }),
  processApprovedWriteOff: (approvalId: string) =>
    request<ApprovalRequestItem>(`/approvals/${approvalId}/process-write-off`, {
      method: "POST",
    }),

  getSupervisorOverview: () => request<SupervisorOverview>("/supervisor/overview"),
  escalateCase: (caseId: string, notes: string) =>
    request<{ sla_event_id: string; event_type: string }>(`/supervisor/cases/${caseId}/escalate`, {
      method: "POST",
      body: JSON.stringify({ notes }),
    }),

  getOperationsDashboard: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const q = qs.toString();
    return request<OperationsDashboard>(`/operations/dashboard${q ? `?${q}` : ""}`);
  },

  // Phase 7: Notifications, Analytics, Reports, CSV Exports, Audit Logs
  getNotifications: (params?: { category?: string; unread_only?: boolean; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params?.category) qs.set("category", params.category);
    if (params?.unread_only) qs.set("unread_only", "true");
    if (params?.page) qs.set("page", String(params.page));
    if (params?.page_size) qs.set("page_size", String(params.page_size));
    const q = qs.toString();
    return request<NotificationListResponse>(`/notifications${q ? `?${q}` : ""}`);
  },
  markNotificationRead: (notificationId: string) =>
    request<NotificationItem>(`/notifications/${notificationId}/read`, { method: "PATCH" }),
  markAllNotificationsRead: () =>
    request<{ marked_count: number }>("/notifications/mark-all-read", { method: "POST" }),
  getNotificationPreferences: () =>
    request<NotificationPreference>("/notifications/preferences"),
  updateNotificationPreferences: (payload: {
    in_app_enabled?: boolean;
    email_enabled?: boolean;
    sms_enabled?: boolean;
    category_preferences?: Record<string, boolean>;
  }) =>
    request<NotificationPreference>("/notifications/preferences", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  getAnalyticsOverview: (params?: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
    }
    const q = qs.toString();
    return request<AnalyticsOverview>(`/analytics/overview${q ? `?${q}` : ""}`);
  },

  getReportTypes: () => request<ReportTypeItem[]>("/reports/types"),
  previewReport: (reportType: string, params?: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
    }
    const q = qs.toString();
    return request<ReportPreviewResponse>(`/reports/${reportType}/preview${q ? `?${q}` : ""}`);
  },
  exportReportCsv: async (reportType: string, params?: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
    }
    const q = qs.toString();
    const headers: Record<string, string> = {};
    const token = getAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(`${env.apiBaseUrl}/reports/${reportType}/export${q ? `?${q}` : ""}`, {
      method: "GET",
      headers,
      credentials: "include",
    });
    if (!res.ok) {
      throw new Error(`CSV export failed (HTTP ${res.status})`);
    }
    return res.blob();
  },

  getAuditLogs: (params?: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
    }
    const q = qs.toString();
    return request<AuditLogListResponse>(`/audit-logs${q ? `?${q}` : ""}`);
  },

  // Administration
  adminListUsers: () => request<AuthenticatedUser[]>("/admin/users"),
  adminUpdateUserStatus: (userId: string, is_active: boolean, reason?: string) =>
    request<AuthenticatedUser>(`/admin/users/${userId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active, reason }),
    }),
  adminUpdateUserRoles: (userId: string, roles: string[], reason?: string) =>
    request<AuthenticatedUser>(`/admin/users/${userId}/roles`, {
      method: "PUT",
      body: JSON.stringify({ roles, reason }),
    }),
  adminListReasonCodes: () =>
    request<
      Array<{
        id: string;
        code: string;
        display_name: string;
        description: string;
        is_active: boolean;
        default_sla_days: number;
        provisional_credit_eligible: boolean;
      }>
    >("/admin/reason-codes"),
  adminListSlaConfigs: () =>
    request<
      Array<{
        id: string;
        reason_code: string;
        reason_display_name: string;
        sla_duration_hours: number;
        warning_threshold_hours: number;
        is_active: boolean;
      }>
    >("/admin/sla-configs"),
  adminSystemInfo: () =>
    request<{
      app_name: string;
      app_env: string;
      write_off_approval_threshold: string;
      access_token_expire_minutes: number;
      refresh_token_expire_days: number;
      login_rate_limit_max_attempts: number;
      integrations: Record<string, string>;
    }>("/admin/system-info"),
};
