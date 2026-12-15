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
});
