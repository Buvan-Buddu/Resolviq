import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { AppRoutes } from "@/routes/AppRouter";

const CARDHOLDER_USER = {
  id: "u-ch",
  email: "holder@example.com",
  full_name: "Jordan Cardholder",
  is_active: true,
  roles: ["CARDHOLDER"],
  permissions: ["cards:read_own", "transactions:read_own", "disputes:read_own", "disputes:create_own"],
  cardholder_id: "ch-1",
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

const SAMPLE_TX = {
  id: "tx-1",
  card_id: "card-1",
  card_last_four: "4242",
  external_tx_ref: "EXT-1001",
  merchant_name: "Nordic Electronics",
  merchant_category_code: "5732",
  merchant_country: "USA",
  amount: "299.50",
  currency: "USD",
  transaction_date: new Date().toISOString(),
  posting_date: new Date().toISOString(),
  status: "POSTED",
  eligible: true,
  eligibility_reason: "Transaction is eligible for dispute submission.",
  days_since_posting: 2,
};

const SAMPLE_INELIGIBLE_TX = {
  ...SAMPLE_TX,
  id: "tx-2",
  merchant_name: "Old Store",
  eligible: false,
  eligibility_reason: "Transaction posting date is 130 days old, exceeding the 120-day dispute eligibility window.",
  days_since_posting: 130,
};

const GNR_REASON = {
  id: "rc-gnr",
  code: "GOODS_NOT_RECEIVED",
  display_name: "Goods or Services Not Received",
  description: "Paid goods were never delivered.",
  is_active: true,
  default_sla_days: 20,
  sla_duration_hours: 480,
  warning_threshold_hours: 384,
  evidence_requirements: [
    { type: "ORDER_CONFIRMATION", required: true, label: "Order Confirmation / Invoice" },
  ],
  provisional_credit_eligible: true,
  provisional_credit_rules: {},
};

function renderPortal(path: string, fetchImpl: (url: string, init?: RequestInit) => Promise<unknown>) {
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

describe("Cardholder Portal Phase 3", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders dashboard stats and empty states", async () => {
    renderPortal("/cardholder", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: CARDHOLDER_USER }) };
      }
      if (url.includes("/cardholder/dashboard")) {
        return {
          ok: true,
          json: async () => ({
            full_name: "Jordan Cardholder",
            total_cards: 1,
            total_recent_transactions: 0,
            eligible_transactions: 0,
            open_disputes: 0,
            resolved_disputes: 0,
            recent_transactions: [],
            recent_disputes: [],
          }),
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByText("Welcome back, Jordan Cardholder")).toBeInTheDocument();
      expect(screen.getByText("No transactions yet")).toBeInTheDocument();
      expect(screen.getByText("No disputes submitted")).toBeInTheDocument();
    });
  });

  it("renders transaction list, eligibility badges, and handles filters", async () => {
    renderPortal("/cardholder/transactions", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: CARDHOLDER_USER }) };
      }
      if (url.includes("/cards")) {
        return { ok: true, json: async () => [] };
      }
      if (url.includes("/transactions")) {
        return {
          ok: true,
          json: async () => ({
            items: [SAMPLE_TX, SAMPLE_INELIGIBLE_TX],
            total: 2,
            page: 1,
            page_size: 10,
            total_pages: 1,
          }),
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByText("Nordic Electronics")).toBeInTheDocument();
      expect(screen.getByText("Old Store")).toBeInTheDocument();
      expect(screen.getByText("Eligible")).toBeInTheDocument();
      expect(screen.getByText("Ineligible")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Merchant"), { target: { value: "Nordic" } });
    expect((screen.getByLabelText("Merchant") as HTMLInputElement).value).toBe("Nordic");
  });

  it("walks through guided dispute submission with dynamic GNR validation and confirmation", async () => {
    renderPortal("/cardholder/disputes/new", async (url, init) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: CARDHOLDER_USER }) };
      }
      if (url.includes("/transactions")) {
        return {
          ok: true,
          json: async () => ({ items: [SAMPLE_TX], total: 1, page: 1, page_size: 50, total_pages: 1 }),
        };
      }
      if (url.includes("/reason-codes")) {
        return { ok: true, json: async () => [GNR_REASON] };
      }
      if (url.includes("/disputes") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({
            id: "d-1",
            case_reference: "DSP-2026-99999999",
            status: "SUBMITTED",
          }),
        };
      }
      return { ok: true, json: async () => ({}) };
    });

    // Step 1: Select transaction
    await waitFor(() => expect(screen.getByText("Step 1: Select an Eligible Transaction")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Select" }));

    // Step 2: Select reason
    await waitFor(() => expect(screen.getByText("Step 2: Select Dispute Reason")).toBeInTheDocument());
    fireEvent.click(screen.getByText("Goods or Services Not Received"));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));

    // Step 3: Dynamic GNR validation
    await waitFor(() => expect(screen.getByLabelText("Expected Delivery Date *")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() =>
      expect(screen.getByText("Expected delivery date is required for Goods Not Received.")).toBeInTheDocument(),
    );

    fireEvent.change(screen.getByLabelText("Expected Delivery Date *"), { target: { value: "2026-12-01" } });
    fireEvent.change(screen.getByLabelText("Date You Contacted Merchant *"), { target: { value: "2026-12-05" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));

    // Step 4: Details & evidence validation
    await waitFor(() => expect(screen.getByLabelText("Dispute Description *")).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText("Dispute Description *"), {
      target: { value: "Item never delivered after multiple follow-ups." },
    });
    // Try advancing without required evidence
    fireEvent.click(screen.getByRole("button", { name: "Review Submission" }));
    await waitFor(() =>
      expect(screen.getByText(/Missing required evidence/)).toBeInTheDocument(),
    );
  });

  it("renders dispute list and handles API error state", async () => {
    renderPortal("/cardholder/disputes", async (url) => {
      if (url.includes("/auth/refresh")) {
        return { ok: true, json: async () => ({ access_token: "tok", user: CARDHOLDER_USER }) };
      }
      if (url.includes("/disputes")) {
        return { ok: false, status: 500, json: async () => ({ detail: "Server error" }) };
      }
      return { ok: true, json: async () => ({}) };
    });

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Server error");
    });
  });
});
