import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { AppRoutes } from "@/routes/AppRouter";
import { setAccessToken } from "@/services/api";

function renderWithRouter(initialPath: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialPath]}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("Frontend authentication and RBAC flows", () => {
  beforeEach(() => {
    setAccessToken(null);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("validates login form inputs and shows API error on failed login", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string) => {
        if (String(url).includes("/auth/refresh")) {
          return { ok: false, status: 401, json: async () => ({ detail: "No session" }) };
        }
        if (String(url).includes("/auth/login")) {
          return {
            ok: false,
            status: 401,
            json: async () => ({ detail: "Invalid email or password." }),
          };
        }
        return { ok: true, json: async () => ({}) };
      }),
    );

    renderWithRouter("/login");
    await waitFor(() => expect(screen.getByRole("heading", { name: "Sign in to ResolvIQ" })).toBeInTheDocument());

    // Submit empty form -> Zod validation errors
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
    await waitFor(() => {
      expect(screen.getByText("Please enter a valid email address.")).toBeInTheDocument();
      expect(screen.getByText("Password is required.")).toBeInTheDocument();
    });

    // Submit invalid credentials -> API error rendered
    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "user@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "WrongPass!2026" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(screen.getByText("Invalid email or password.")).toBeInTheDocument();
    });
  });

  it("validates registration form password policy", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ detail: "No session" }),
      }),
    );

    renderWithRouter("/register");
    await waitFor(() => expect(screen.getByRole("heading", { name: "Cardholder Registration" })).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Alice" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "alice@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "weak" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "mismatch" } });
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }));

    await waitFor(() => {
      expect(screen.getByText("Password must be at least 12 characters.")).toBeInTheDocument();
      expect(screen.getByText("Passwords do not match.")).toBeInTheDocument();
    });
  });

  it("redirects unauthenticated users from protected routes to login", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Unauthorized" }),
      }),
    );

    renderWithRouter("/analyst");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in to ResolvIQ" })).toBeInTheDocument();
    });
  });

  it("logs in, redirects by role, enforces role guard, and logs out", async () => {
    const analystUser = {
      id: "u-1",
      email: "analyst@example.com",
      full_name: "Analyst User",
      is_active: true,
      roles: ["DISPUTE_ANALYST"],
      permissions: ["cases:read_assigned"],
      cardholder_id: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string) => {
        if (String(url).includes("/auth/refresh")) {
          return { ok: false, status: 401, json: async () => ({ detail: "No session" }) };
        }
        if (String(url).includes("/auth/login")) {
          return {
            ok: true,
            json: async () => ({
              access_token: "in-memory-jwt",
              token_type: "bearer",
              expires_in: 900,
              user: analystUser,
            }),
          };
        }
        if (String(url).includes("/auth/logout")) {
          return { ok: true, json: async () => ({ message: "Logged out successfully." }) };
        }
        if (String(url).includes("/analyst/dashboard")) {
          return {
            ok: true,
            json: async () => ({
              total_open_cases: 0,
              assigned_cases: 0,
              unassigned_cases: 0,
              awaiting_information_cases: 0,
              nearing_sla_breach_cases: 0,
              breached_cases: 0,
              resolved_today_cases: 0,
              average_case_age_hours: null,
            }),
          };
        }
        return { ok: true, json: async () => ({}) };
      }),
    );

    renderWithRouter("/login");
    await waitFor(() => expect(screen.getByRole("heading", { name: "Sign in to ResolvIQ" })).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "analyst@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "StrongPassword!2026" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    // Redirects to /analyst workspace
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Dispute Analyst Dashboard" })).toBeInTheDocument();
    });
    expect(localStorage.length).toBe(0);

    // Logout clears state and navigates to /login
    fireEvent.click(screen.getByRole("button", { name: "Sign Out" }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in to ResolvIQ" })).toBeInTheDocument();
    });
  });

  it("blocks unauthorized role from admin route via Access Denied", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string) => {
        if (String(url).includes("/auth/refresh")) {
          return {
            ok: true,
            json: async () => ({
              access_token: "restored-jwt",
              token_type: "bearer",
              expires_in: 900,
              user: {
                id: "u-2",
                email: "holder@example.com",
                full_name: "Cardholder User",
                is_active: true,
                roles: ["CARDHOLDER"],
                permissions: ["disputes:read_own"],
                cardholder_id: "ch-1",
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            }),
          };
        }
        return { ok: true, json: async () => ({}) };
      }),
    );

    renderWithRouter("/admin");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Access Denied" })).toBeInTheDocument();
    });
  });

  it.each([
    {
      role: "CARDHOLDER",
      expectedText: /Welcome/i,
    },
    {
      role: "DISPUTE_ANALYST",
      expectedText: /Analyst Dashboard/i,
    },
    {
      role: "DISPUTE_SUPERVISOR",
      expectedText: /Supervisor Workspace/i,
    },
    {
      role: "OPERATIONS_MANAGER",
      expectedText: /Operations Management Dashboard/i,
    },
    {
      role: "ADMINISTRATOR",
      expectedText: /Administration Console/i,
    },
  ])("routes $role to its role-specific dashboard after common login", async ({ role, expectedText }) => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string) => {
        const u = String(url);
        if (u.includes("/auth/refresh")) {
          return { ok: false, status: 401, json: async () => ({ detail: "No session" }) };
        }
        if (u.includes("/auth/login")) {
          return {
            ok: true,
            json: async () => ({
              access_token: "jwt-token",
              token_type: "bearer",
              expires_in: 900,
              user: {
                id: "u-role",
                email: "user@resolviq.com",
                full_name: `${role} User`,
                is_active: true,
                roles: [role],
                permissions: [],
                cardholder_id: role === "CARDHOLDER" ? "ch-1" : null,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            }),
          };
        }
        if (u.includes("/cardholder/dashboard")) {
          return {
            ok: true,
            json: async () => ({
              cardholder_name: "CARDHOLDER User",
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
        if (u.includes("/analyst/dashboard")) {
          return {
            ok: true,
            json: async () => ({
              total_open_cases: 0,
              assigned_cases: 0,
              unassigned_cases: 0,
              awaiting_information_cases: 0,
              nearing_sla_breach_cases: 0,
              breached_cases: 0,
              resolved_today_cases: 0,
              avg_case_age_hours: null,
            }),
          };
        }
        if (u.includes("/supervisor/overview")) {
          return {
            ok: true,
            json: async () => ({
              total_team_open_cases: 0,
              unassigned_cases: 0,
              pending_approvals_count: 0,
              at_risk_disputes_count: 0,
              breached_disputes_count: 0,
              resolved_today_count: 0,
              team_workload: [],
              pending_approvals: [],
              at_risk_cases: [],
              breached_cases: [],
              escalations: [],
              recent_escalations: [],
              recent_approvals: [],
              escalation_history: [],
              approval_history: [],
              performance: { total_resolved: 0, total_closed: 0 },
            }),
          };
        }
        if (u.includes("/operations/dashboard")) {
          return {
            ok: true,
            json: async () => ({
              total_disputes: 0,
              open_disputes: 0,
              closed_disputes: 0,
              pending_approvals: 0,
              at_risk_cases: 0,
              breached_cases: 0,
              avg_resolution_hours: null,
              total_write_off_amount: "0.00",
              total_provisional_credit_amount: "0.00",
              disputes_by_status: [],
              disputes_by_reason_code: [],
              analyst_workload: [],
            }),
          };
        }
        return { ok: true, json: async () => ({ items: [], unread_count: 0 }) };
      }),
    );

    renderWithRouter("/login");
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in to ResolvIQ" })).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "user@resolviq.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "StrongPass123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: expectedText })).toBeInTheDocument();
    });
  });
});
