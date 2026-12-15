import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { AppRoutes } from "@/routes/AppRouter";

const SUPERVISOR_USER = {
  id: "u-sup",
  email: "sup@example.com",
  full_name: "Sam Supervisor",
  is_active: true,
  roles: ["DISPUTE_SUPERVISOR"],
  permissions: ["approvals:review", "cases:read_team", "cases:reassign"],
  cardholder_id: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const OPS_USER = {
  id: "u-ops",
  email: "ops@example.com",
  full_name: "Olivia Ops",
  is_active: true,
  roles: ["OPERATIONS_MANAGER"],
  permissions: ["metrics:read_org", "reconciliation:read"],
  cardholder_id: null,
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

describe("Supervisor & Operations Phase 6 UI", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders supervisor workspace, pending approvals, workload, SLA escalations, and approval dialog", async () => {
    renderApp("/supervisor", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: SUPERVISOR_USER }) };
      }
      if (url.includes("/supervisor/overview")) {
        return {
          ok: true,
          json: async () => ({
            pending_approvals_count: 1,
            at_risk_count: 1,
            breached_count: 1,
            pending_approvals: [
              {
                id: "apr-1",
                approval_reference: "APR-2026-11112222",
                dispute_id: "d-1",
                case_reference: "DSP-2026-9001",
                requested_by_id: "u-ana",
                requested_by_name: "Alex Analyst",
                assigned_supervisor_id: "u-sup",
                approved_by_id: null,
                approved_by_name: null,
                approval_type: "WRITE_OFF",
                requested_amount: "750.00",
                currency: "USD",
                status: "PENDING",
                reason: "High-value merchant insolvency",
                decision_notes: null,
                decided_at: null,
                audit_reference: null,
                write_off_processed_at: null,
                write_off_ledger_id: null,
                write_off_error: null,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
            approval_history: [],
            at_risk_cases: [],
            breached_cases: [],
            team_workload: [
              {
                id: "u-ana",
                full_name: "Alex Analyst",
                email: "alex@example.com",
                roles: ["DISPUTE_ANALYST"],
                active_cases_count: 4,
                breached_cases_count: 1,
              },
            ],
            escalations: [
              {
                id: "esc-1",
                dispute_id: "d-1",
                case_reference: "DSP-2026-9001",
                merchant_name: "Apex Store",
                event_type: "BREACHED",
                event_at: new Date().toISOString(),
                notes: "SLA breached",
              },
            ],
            performance: {
              total_resolved: 8,
              total_closed: 5,
              sla_breach_rate_percent: 12.5,
            },
          }),
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Supervisor Workspace" })).toBeInTheDocument();
      expect(screen.getByText(/APR-2026-11112222/)).toBeInTheDocument();
      expect(screen.getByText("4 active")).toBeInTheDocument();
      expect(screen.getByText("SLA Breached")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => {
      expect(screen.getByText("Approve Write-Off (APR-2026-11112222)")).toBeInTheDocument();
    });
  });

  it("renders operations manager dashboard with real metrics and role navigation", async () => {
    renderApp("/operations", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: OPS_USER }) };
      }
      if (url.includes("/operations/dashboard")) {
        return {
          ok: true,
          json: async () => ({
            total_disputes: 25,
            open_disputes: 15,
            closed_disputes: 10,
            pending_approvals: 2,
            at_risk_cases: 3,
            breached_cases: 1,
            average_resolution_hours: 36.4,
            disputes_by_status: [{ status: "UNDER_REVIEW", count: 10 }],
            disputes_by_reason_code: [{ reason_code: "FRAUD", display_name: "Fraud", count: 12 }],
            analyst_workload: [],
            write_off_total: "1250.00",
            provisional_credit_total: "3400.00",
          }),
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Operations Management Dashboard" })).toBeInTheDocument();
      expect(screen.getByText("25")).toBeInTheDocument();
      expect(screen.getByText("USD 1250.00")).toBeInTheDocument();
      expect(screen.getByText("USD 3400.00")).toBeInTheDocument();
      expect(screen.getByRole("link", { name: "Reconciliation" })).toBeInTheDocument();
    });
  });

  it("handles operations dashboard API error state", async () => {
    renderApp("/operations", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: OPS_USER }) };
      }
      if (url.includes("/operations/dashboard")) {
        return { ok: false, status: 500, json: async () => ({ detail: "Operations unavailable" }) };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Operations unavailable");
    });
  });
});
