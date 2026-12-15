import { render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { AppRoutes } from "@/routes/AppRouter";

const OPS_USER = {
  id: "u-ops",
  email: "ops@example.com",
  full_name: "Olivia Operations",
  is_active: true,
  roles: ["OPERATIONS_MANAGER"],
  permissions: ["reconciliation:read", "reports:read_operational"],
  cardholder_id: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const ANALYST_USER = {
  id: "u-ana",
  email: "ana@example.com",
  full_name: "Alex Analyst",
  is_active: true,
  roles: ["DISPUTE_ANALYST"],
  permissions: ["cases:read_assigned", "cases:operate", "credits:operate", "network:operate"],
  cardholder_id: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const SAMPLE_CASE_DETAIL = {
  id: "case-1",
  case_reference: "DSP-2026-50001",
  status: "MERCHANT_RESPONDED",
  resolution_outcome: null,
  reason_code: "FRAUD",
  reason_display_name: "Unauthorized / Fraudulent Transaction",
  dispute_amount: "250.00",
  currency: "USD",
  description: "Unrecognized charge",
  reason_details: {},
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
  assigned_analyst_id: "u-ana",
  assigned_analyst_name: "Alex Analyst",
  assigned_at: new Date().toISOString(),
  sla: {
    sla_started_at: new Date().toISOString(),
    sla_due_at: new Date(Date.now() + 86400000).toISOString(),
    remaining_seconds: 86400,
    sla_status: "ON_TRACK",
    warning_threshold_hours: 48,
    is_overdue: false,
  },
  cardholder_id: "ch-1",
  cardholder_name: "Jordan Holder",
  cardholder_email: "holder@example.com",
  cardholder_customer_ref: "CH-1",
  transaction_id: "tx-1",
  external_tx_ref: "TX-1",
  merchant_name: "Global Goods",
  transaction_amount: "250.00",
  transaction_currency: "USD",
  transaction_date: new Date().toISOString(),
  posting_date: new Date().toISOString(),
  masked_pan: "****-****-****-4242",
  card_last_four: "4242",
  evidences: [],
  internal_notes: [],
  information_requests: [],
  timeline: [],
};

function renderApp(path: string, fetchImpl: (url: string) => Promise<unknown>) {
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

describe("Financial & Network Phase 5 UI", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders financial reconciliation page and ledger table for operations manager", async () => {
    renderApp("/operations/reconciliation", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: OPS_USER }) };
      }
      if (url.includes("/credits/reconciliation")) {
        return {
          ok: true,
          json: async () => ({
            checked_at: new Date().toISOString(),
            total_credits_checked: 2,
            total_ledger_entries_checked: 2,
            consistent_count: 2,
            mismatch_count: 0,
            mismatches: [],
          }),
        };
      }
      if (url.includes("/credits/ledger")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "led-1",
              dispute_id: "case-1",
              provisional_credit_id: "pc-1",
              transaction_type: "PROVISIONAL_CREDIT_ISSUE",
              amount: "250.00",
              currency: "USD",
              direction: "CREDIT",
              reference_id: "LED-2026-AABBCCDD",
              processing_reference: "CMS-CR-12345",
              idempotency_key: "ledger-post:pc-1",
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Financial Reconciliation" })).toBeInTheDocument();
      expect(screen.getByText("LED-2026-AABBCCDD")).toBeInTheDocument();
      expect(screen.getByText("All provisional credits match append-only ledger entries.")).toBeInTheDocument();
    });
  });

  it("renders credit eligibility, credit history, network submission, merchant response, and pre-arb panels", async () => {
    renderApp("/analyst/cases/case-1/investigate", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: ANALYST_USER }) };
      }
      if (url.includes("/analyst/cases/case-1")) {
        return { ok: true, json: async () => SAMPLE_CASE_DETAIL };
      }
      if (url.includes("/credits/eligibility/case-1")) {
        return {
          ok: true,
          json: async () => ({
            dispute_id: "case-1",
            dispute_reference: "DSP-2026-50001",
            dispute_amount: "250.00",
            currency: "USD",
            reason_code: "FRAUD",
            eligibility_status: "POSTED",
            configured_threshold: "5000.00",
            explanation: "Provisional credit already exists with status POSTED.",
            existing_credit_id: "pc-1",
            existing_credit_status: "POSTED",
          }),
        };
      }
      if (url.includes("/credits/pc-1/history")) {
        return {
          ok: true,
          json: async () => ({
            credit: { id: "pc-1" },
            ledger_entries: [
              {
                id: "led-1",
                dispute_id: "case-1",
                provisional_credit_id: "pc-1",
                transaction_type: "PROVISIONAL_CREDIT_ISSUE",
                amount: "250.00",
                currency: "USD",
                direction: "CREDIT",
                reference_id: "LED-2026-11223344",
                processing_reference: "CMS-CR-999",
                idempotency_key: "k1",
                created_at: new Date().toISOString(),
              },
            ],
          }),
        };
      }
      if (url.includes("/credits/case-1")) {
        return {
          ok: true,
          json: async () => ({
            id: "pc-1",
            dispute_id: "case-1",
            reference_id: "PC-2026-1111",
            idempotency_key: "pc-req:case-1",
            amount: "250.00",
            currency: "USD",
            status: "POSTED",
            external_cms_ref: "CMS-CR-999",
            reversal_reference: null,
            attempt_count: 1,
            last_error: null,
            requested_at: new Date().toISOString(),
            posted_at: new Date().toISOString(),
            reversed_at: null,
            failed_at: null,
          }),
        };
      }
      if (url.includes("/network/submissions")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "sub-1",
              dispute_id: "case-1",
              submission_type: "INITIAL_CHARGEBACK",
              network_reference: "NET-CB-777",
              idempotency_key: "cb-1",
              submission_status: "ACKNOWLEDGED",
              justification: null,
              attempt_count: 1,
              last_error: null,
              submitted_at: new Date().toISOString(),
              acknowledged_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (url.includes("/network/merchant-responses")) {
        return {
          ok: true,
          json: async () => [
            {
              id: "mr-1",
              dispute_id: "case-1",
              network_submission_id: "sub-1",
              response_type: "REPRESENTMENT",
              merchant_evidence_ref: "sim://merchant-evidence/NET-CB-777/delivery-proof.pdf",
              description: "Merchant submitted representment evidence.",
              received_at: new Date().toISOString(),
              reviewed_by_id: null,
              reviewed_at: null,
              review_decision: null,
              review_notes: null,
            },
          ],
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByText("Provisional Credit Eligibility")).toBeInTheDocument();
      expect(screen.getByText("PC-2026-1111")).toBeInTheDocument();
      expect(screen.getByText("LED-2026-11223344")).toBeInTheDocument();
      expect(screen.getAllByText(/NET-CB-777/).length).toBeGreaterThanOrEqual(2);
      expect(screen.getByText("REPRESENTMENT")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Submit Pre-Arbitration" })).toBeInTheDocument();
    });
  });

  it("handles reconciliation API failure state", async () => {
    renderApp("/operations/reconciliation", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: OPS_USER }) };
      }
      if (url.includes("/credits/reconciliation")) {
        return { ok: false, status: 500, json: async () => ({ detail: "Reconciliation failed" }) };
      }
      return { ok: true, json: async () => [] };
    });

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Reconciliation failed");
    });
  });
});
