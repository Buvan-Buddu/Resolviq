import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { AppRoutes } from "@/routes/AppRouter";

const OPS_USER = {
  id: "u-ops",
  email: "ops@example.com",
  full_name: "Olivia Ops",
  is_active: true,
  roles: ["OPERATIONS_MANAGER"],
  permissions: ["metrics:read_org", "reports:read_operational", "reconciliation:read"],
  cardholder_id: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const CARDHOLDER_USER = {
  id: "u-ch",
  email: "ch@example.com",
  full_name: "Chris Cardholder",
  is_active: true,
  roles: ["CARDHOLDER"],
  permissions: ["profile:read_own"],
  cardholder_id: "ch-1",
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

function renderApp(path: string, fetchImpl: (url: string, init?: RequestInit) => Promise<unknown>) {
  vi.stubGlobal("fetch", vi.fn().mockImplementation(fetchImpl));
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("Phase 7 — Notifications, Analytics, Reports, CSV & Audit", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("renders Notification Center, unread badge, mark-read, and protected preferences", async () => {
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (url.includes("/auth/refresh")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({ access_token: "tok", user: CARDHOLDER_USER }),
        };
      }
      if (url.includes("/notifications/preferences")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            user_id: "u-ch",
            in_app_enabled: true,
            email_enabled: false,
            sms_enabled: false,
            category_preferences: { DISPUTE: true, FINANCIAL: true, SECURITY: true },
            protected_categories: ["SECURITY", "FINANCIAL"],
          }),
        };
      }
      if (url.includes("/notifications/n-1/read") && init?.method === "PATCH") {
        return {
          ok: true,
          status: 200,
          json: async () => ({ id: "n-1", delivery_status: "READ", read_at: new Date().toISOString() }),
        };
      }
      if (url.includes("/notifications")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            items: [
              {
                id: "n-1",
                recipient_id: "u-ch",
                dispute_id: null,
                notification_type: "DISPUTE_SUBMITTED",
                category: "DISPUTE",
                channel: "IN_APP",
                title: "Dispute Submitted",
                message: "Case DSP-1001 submitted",
                action_url: "/disputes/d-1",
                delivery_status: "DELIVERED",
                delivery_attempts: 1,
                last_error: null,
                read_at: null,
                created_at: new Date().toISOString(),
              },
            ],
            total: 1,
            unread_count: 1,
            page: 1,
            page_size: 50,
          }),
        };
      }
      return { ok: true, status: 200, json: async () => ({}) };
    });

    renderApp("/notifications", fetchMock);

    await waitFor(() => expect(screen.getByText("Case DSP-1001 submitted")).toBeInTheDocument());
    expect(screen.getByTestId("unread-badge")).toHaveTextContent("1");

    const markBtn = screen.getByRole("button", { name: "Mark read" });
    fireEvent.click(markBtn);
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/notifications/n-1/read"),
        expect.objectContaining({ method: "PATCH" }),
      ),
    );
  });

  it("renders Analytics Dashboard, Reports preview + CSV export, and Audit Logs for Operations Manager", async () => {
    const createObjectUrlSpy = vi.fn(() => "blob:mock-csv");
    const revokeObjectUrlSpy = vi.fn();
    vi.stubGlobal("URL", {
      ...URL,
      createObjectURL: createObjectUrlSpy,
      revokeObjectURL: revokeObjectUrlSpy,
    });

    const fetchMock = vi.fn(async (url: string) => {
      if (url.includes("/auth/refresh")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({ access_token: "tok", user: OPS_USER }),
        };
      }
      if (url.includes("/analytics/overview")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            disputes: {
              total_disputes: 12,
              open_disputes: 5,
              resolved_disputes: 4,
              closed_disputes: 3,
              by_status: [{ key: "SUBMITTED", label: "Submitted", count: 5 }],
              by_reason_code: [{ key: "FRAUD", label: "Fraud", count: 7 }],
              by_date: [{ date: "2026-12-15", count: 3 }],
              top_merchants: [],
            },
            sla: {
              total_sla_cases: 12,
              on_track_cases: 10,
              at_risk_cases: 1,
              breached_cases: 1,
              sla_compliance_percentage: 91.67,
              avg_resolution_hours: 18.5,
              breach_trends: [],
            },
            financial: {
              credits_requested: 2,
              credits_posted: 4,
              credits_reversed: 1,
              credits_failed: 0,
              total_posted_amount: "450.00",
              total_reversed_amount: "100.00",
              total_write_off_amount: "75.00",
              approved_write_offs: 1,
              rejected_write_offs: 0,
              reconciliation_mismatches: 0,
            },
            workforce: {
              analyst_workloads: [
                {
                  analyst_id: "a-1",
                  analyst_name: "Alice Analyst",
                  assigned_open_cases: 3,
                  resolved_cases: 4,
                  avg_handling_hours: 12.4,
                },
              ],
              total_reassignments: 1,
            },
          }),
        };
      }
      if (url.includes("/reports/types")) {
        return {
          ok: true,
          status: 200,
          json: async () => [{ type: "DISPUTE_SUMMARY", title: "Dispute Summary Report" }],
        };
      }
      if (url.includes("/reports/DISPUTE_SUMMARY/preview")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            report_type: "DISPUTE_SUMMARY",
            title: "Dispute Summary Report",
            columns: ["case_reference", "merchant_name", "dispute_amount"],
            rows: [{ case_reference: "DSP-9001", merchant_name: "Acme", dispute_amount: "99.00" }],
            total: 1,
            page: 1,
            page_size: 50,
          }),
        };
      }
      if (url.includes("/reports/DISPUTE_SUMMARY/export")) {
        return {
          ok: true,
          status: 200,
          blob: async () => new Blob(["case_reference\nDSP-9001\n"], { type: "text/csv" }),
        };
      }
      if (url.includes("/audit-logs")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            items: [
              {
                id: "aud-1",
                actor_id: "u-ops",
                actor_email: "ops@example.com",
                action: "REPORT_EXPORTED",
                entity_type: "report",
                entity_id: "rep-1",
                before_data: null,
                after_data: null,
                request_metadata: null,
                created_at: new Date().toISOString(),
              },
            ],
            total: 1,
            page: 1,
            page_size: 50,
          }),
        };
      }
      return { ok: true, status: 200, json: async () => ({ items: [], unread_count: 0 }) };
    });

    // 1. Analytics Dashboard
    const { unmount } = renderApp("/analytics", fetchMock);
    await waitFor(() => expect(screen.getByText("Analytics & Performance")).toBeInTheDocument());
    expect(screen.getByText("91.67%")).toBeInTheDocument();
    expect(screen.getByText("Alice Analyst")).toBeInTheDocument();
    unmount();

    // 2. Reports & CSV Export
    const { unmount: unmountRep } = renderApp("/reports", fetchMock);
    await waitFor(() => expect(screen.getByText("DSP-9001")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Export CSV" }));
    await waitFor(() => expect(createObjectUrlSpy).toHaveBeenCalled());
    unmountRep();

    // 3. Audit Logs
    renderApp("/audit-logs", fetchMock);
    await waitFor(() => expect(screen.getByText("REPORT_EXPORTED")).toBeInTheDocument());
  });
});
