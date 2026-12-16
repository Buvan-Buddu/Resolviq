import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Bell,
  CreditCard,
  FileSpreadsheet,
  FileWarning,
  KeyRound,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  PlusCircle,
  ScrollText,
  ShieldCheck,
  UserCheck,
  UserPlus,
  X,
} from "lucide-react";
import { NotificationBell } from "@/components/notifications/NotificationBell";
import { env } from "@/config/env";
import { useAuth } from "@/context/AuthContext";
import { getDefaultRouteForRoles } from "@/types/auth";

export function AppLayout() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();

  const workspacePath = user ? getDefaultRouteForRoles(user.roles) : "/login";

  const isCardholder = Boolean(user?.roles.includes("CARDHOLDER"));
  const isAnalyst = Boolean(user?.roles.includes("DISPUTE_ANALYST"));
  const isSupervisor = Boolean(user?.roles.includes("DISPUTE_SUPERVISOR"));
  const isOpsManager = Boolean(user?.roles.includes("OPERATIONS_MANAGER"));
  const isAdmin = Boolean(user?.roles.includes("ADMINISTRATOR"));

  const rawRoleNav = [
    ...(isCardholder
      ? [
          { to: "/cardholder", label: "Dashboard", icon: LayoutDashboard },
          { to: "/cardholder/cards", label: "My Cards", icon: CreditCard },
          { to: "/cardholder/transactions", label: "Transactions", icon: ArrowLeftRight },
          { to: "/cardholder/disputes", label: "My Disputes", icon: FileWarning },
          { to: "/cardholder/disputes/new", label: "Raise Dispute", icon: PlusCircle },
        ]
      : []),
    ...(isAnalyst
      ? [
          { to: "/analyst", label: "Analyst Dashboard", icon: LayoutDashboard },
          { to: "/analyst/cases", label: "Case Queue", icon: FileWarning },
          { to: "/analyst/unassigned", label: "Unassigned Cases", icon: ArrowLeftRight },
        ]
      : []),
    ...(isSupervisor
      ? [
          { to: "/supervisor", label: "Supervisor Dashboard", icon: LayoutDashboard },
          { to: "/analyst/cases", label: "Team Queue", icon: FileWarning },
          { to: "/analyst/unassigned", label: "Unassigned Cases", icon: ArrowLeftRight },
          { to: "/supervisor/workload", label: "Team Workload", icon: UserCheck },
          { to: "/audit-logs", label: "Audit Logs", icon: ScrollText },
        ]
      : []),
    ...(isOpsManager
      ? [
          { to: "/operations", label: "Operations Dashboard", icon: LayoutDashboard },
          { to: "/analytics", label: "Analytics", icon: BarChart3 },
          { to: "/reports", label: "Reports & CSV", icon: FileSpreadsheet },
          { to: "/operations/reconciliation", label: "Reconciliation", icon: FileWarning },
          { to: "/audit-logs", label: "Audit Logs", icon: ScrollText },
        ]
      : []),
    ...(isAdmin
      ? [
          { to: "/admin", label: "Admin Console", icon: ShieldCheck },
          { to: "/analytics", label: "Analytics", icon: BarChart3 },
          { to: "/reports", label: "Reports & CSV", icon: FileSpreadsheet },
          { to: "/audit-logs", label: "Audit Logs", icon: ScrollText },
        ]
      : []),
  ];

  const dedupedRoleNav = rawRoleNav.filter(
    (item, idx, arr) => arr.findIndex((other) => other.to === item.to) === idx,
  );

  const navItems = isAuthenticated
    ? [
        ...(dedupedRoleNav.length > 0
          ? dedupedRoleNav
          : [{ to: workspacePath, label: "Workspace", icon: LayoutDashboard }]),
        { to: "/notifications", label: "Notifications", icon: Bell },
        { to: "/profile", label: "Profile & Security", icon: UserCheck },
        { to: "/", label: "Platform Health", icon: Activity },
      ]
    : [
        { to: "/login", label: "Sign In", icon: LogIn },
        { to: "/register", label: "Register", icon: UserPlus },
        { to: "/forgot-password", label: "Forgot Password", icon: KeyRound },
        { to: "/", label: "Platform Health", icon: Activity },
      ];

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-slate-50 text-slate-900">
      <aside className="hidden md:flex md:w-64 md:flex-col bg-slate-950 text-slate-100 border-r border-slate-800">
        <div className="h-16 flex items-center gap-2.5 px-6 border-b border-slate-800">
          <ShieldCheck className="h-6 w-6 text-blue-400" />
          <span className="text-lg font-semibold tracking-tight">{env.appName}</span>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-blue-600/20 text-blue-300 border border-blue-500/30"
                      : "text-slate-300 hover:bg-slate-900 hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 text-xs text-slate-400 space-y-2">
          {isAuthenticated && user ? (
            <>
              <div className="truncate font-medium text-slate-200">{user.full_name}</div>
              <button
                type="button"
                onClick={handleLogout}
                className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-slate-300 hover:bg-slate-900 hover:text-white"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </>
          ) : (
            <span>Phase 2 — Auth & RBAC</span>
          )}
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="md:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
              aria-label="Toggle navigation menu"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <div className="flex items-center gap-2 md:hidden">
              <ShieldCheck className="h-5 w-5 text-blue-700" />
              <span className="font-semibold text-slate-900">{env.appName}</span>
            </div>
            <span className="hidden md:inline text-sm font-medium text-slate-500">
              Banking Dispute Resolution Platform
            </span>
          </div>

          <div className="flex items-center gap-3">
            {isAuthenticated && user ? (
              <>
                <NotificationBell />
                <span className="inline-flex items-center rounded-full bg-blue-50 border border-blue-200 px-2.5 py-1 text-xs font-medium text-blue-700">
                  {user.roles[0]}
                </span>
              </>
            ) : (
              <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
                Guest
              </span>
            )}
          </div>
        </header>

        {mobileMenuOpen && (
          <nav className="md:hidden bg-slate-950 text-slate-100 px-4 py-3 space-y-1 border-b border-slate-800">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium ${
                      isActive ? "bg-blue-600/20 text-blue-300" : "text-slate-300"
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </NavLink>
              );
            })}
            {isAuthenticated && (
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false);
                  void handleLogout();
                }}
                className="flex w-full items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium text-slate-300"
              >
                <LogOut className="h-4 w-4" />
                Sign Out
              </button>
            )}
          </nav>
        )}

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
