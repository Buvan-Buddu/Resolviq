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
  permissions: ["cases:read_assigned", "cases:read_team", "cases:reassign", "cases:operate"],
  cardholder_id: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const CARDHOLDER_USER = {
  id: "u-ch",
  email: "holder@example.com",
  full_name: "Jordan Holder",
  is_active: true,
  roles: ["CARDHOLDER"],
  permissions: ["disputes:read_own"],
  cardholder_id: "ch-1",
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const SAMPLE_CASE = {
  id: "case-1",
  case_reference: "DSP-2026-10001",
  status: "SUBMITTED",
  reason_code: "FRAUD",
  reason_display_name: "Unauthorized / Fraudulent Transaction",
  dispute_amount: "450.00",
  currency: "USD",
  merchant_name: "Apex Retail",
  external_tx_ref: "TX-9988",
  cardholder_name: "Jordan Holder",
  assigned_analyst_id: null,
  assigned_analyst_name: null,
  created_at: new Date().toISOString(),
  sla: {
    sla_started_at: new Date().toISOString(),
    sla_due_at: new Date(Date.now() + 3600 * 1000 * 10).toISOString(),
    remaining_seconds: 36000,
    sla_status: "AT_RISK",
    warning_threshold_hours: 48,
    is_overdue: false,
  },
};

const SAMPLE_DETAIL = {
  ...SAMPLE_CASE,
  resolution_outcome: null,
  description: "Unrecognized purchase",
  reason_details: {},
  updated_at: new Date().toISOString(),
  assigned_at: null,
  cardholder_id: "ch-1",
  cardholder_email: "holder@example.com",
  cardholder_customer_ref: "CH-1001",
  transaction_id: "tx-1",
  transaction_amount: "450.00",
  transaction_currency: "USD",
  transaction_date: new Date().toISOString(),
  posting_date: new Date().toISOString(),
  masked_pan: "****-****-****-4242",
  card_last_four: "4242",
  evidences: [],
  internal_notes: [
    {
      id: "n-1",
      dispute_id: "case-1",
      author_id: "u-sup",
      author_name: "Sam Supervisor",
      content: "Initial internal check.",
      is_internal: true,
      created_at: new Date().toISOString(),
    },
  ],
  information_requests: [],
  timeline: [
    {
      id: "t-1",
      action_type: "CREATED",
      actor_id: "u-ch",
      actor_name: "Jordan Holder",
      previous_status: null,
      new_status: "SUBMITTED",
      description: "Dispute DSP-2026-10001 submitted.",
      created_at: new Date().toISOString(),
    },
  ],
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

describe("Analyst Workspace Phase 4", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders analyst dashboard metrics", async () => {
    renderApp("/analyst", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: SUPERVISOR_USER }) };
      }
      if (url.includes("/analyst/dashboard")) {
        return {
          ok: true,
          json: async () => ({
            total_open_cases: 12,
            assigned_cases: 9,
            unassigned_cases: 3,
            awaiting_information_cases: 2,
            nearing_sla_breach_cases: 4,
            breached_cases: 1,
            resolved_today_cases: 5,
            average_case_age_hours: 18.5,
          }),
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByText("12")).toBeInTheDocument();
      expect(screen.getByText("Open Cases")).toBeInTheDocument();
      expect(screen.getByText("Breached Cases")).toBeInTheDocument();
    });
  });

  it("renders case queue, SLA indicators, filters, and assignment dialog", async () => {
    renderApp("/analyst/cases", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: SUPERVISOR_USER }) };
      }
      if (url.includes("/analyst/team-workload")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "u-a1",
              full_name: "Alex Analyst",
              email: "alex@example.com",
              roles: ["DISPUTE_ANALYST"],
              active_cases_count: 2,
              breached_cases_count: 0,
            },
          ],
        };
      }
      if (url.includes("/analyst/cases")) {
        return {
          ok: true,
          json: async () => ({
            items: [SAMPLE_CASE],
            total: 1,
            page: 1,
            page_size: 15,
            total_pages: 1,
          }),
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByText("DSP-2026-10001")).toBeInTheDocument();
      expect(screen.getAllByText("At Risk").length).toBeGreaterThanOrEqual(2);
    });

    fireEvent.click(screen.getByRole("button", { name: "Assign" }));
    await waitFor(() => {
      expect(screen.getByText("Assign Case (DSP-2026-10001)")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    fireEvent.change(screen.getByLabelText("Search cases"), { target: { value: "Apex" } });
    expect((screen.getByLabelText("Search cases") as HTMLInputElement).value).toBe("Apex");
  });

  it("renders investigation workspace with internal notes, timeline, and request info dialog", async () => {
    renderApp("/analyst/cases/case-1/investigate", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: SUPERVISOR_USER }) };
      }
      if (url.includes("/analyst/cases/case-1")) {
        return { ok: true, json: async () => SAMPLE_DETAIL };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByText("Initial internal check.")).toBeInTheDocument();
      expect(screen.getByText("Dispute DSP-2026-10001 submitted.")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Request Information" }));
    await waitFor(() => {
      expect(screen.getByText("Request Cardholder Information")).toBeInTheDocument();
    });
  });

  it("blocks cardholder from accessing analyst routes", async () => {
    renderApp("/analyst/cases", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: CARDHOLDER_USER }) };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Access Denied" })).toBeInTheDocument();
    });
  });
});
