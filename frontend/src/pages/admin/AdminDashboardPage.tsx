import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ScrollText, Settings, ShieldCheck, Users } from "lucide-react";
import { apiClient } from "@/services/api";
import type { RoleCode } from "@/types/auth";

const ALL_ROLES: RoleCode[] = [
  "CARDHOLDER",
  "DISPUTE_ANALYST",
  "DISPUTE_SUPERVISOR",
  "OPERATIONS_MANAGER",
  "ADMINISTRATOR",
];

type AdminTab = "users" | "reason-codes" | "sla" | "system";

export function AdminDashboardPage() {
  const [tab, setTab] = useState<AdminTab>("users");
  const [roleDrafts, setRoleDrafts] = useState<Record<string, RoleCode>>({});
  const [actionError, setActionError] = useState<string | null>(null);
  const qc = useQueryClient();

  const usersQuery = useQuery({
    queryKey: ["admin", "users"],
    queryFn: () => apiClient.adminListUsers(),
  });

  const reasonCodesQuery = useQuery({
    queryKey: ["admin", "reason-codes"],
    queryFn: () => apiClient.adminListReasonCodes(),
    enabled: tab === "reason-codes",
  });

  const slaConfigsQuery = useQuery({
    queryKey: ["admin", "sla-configs"],
    queryFn: () => apiClient.adminListSlaConfigs(),
    enabled: tab === "sla",
  });

  const systemInfoQuery = useQuery({
    queryKey: ["admin", "system-info"],
    queryFn: () => apiClient.adminSystemInfo(),
    enabled: tab === "system",
  });

  const statusMutation = useMutation({
    mutationFn: ({ userId, active }: { userId: string; active: boolean }) =>
      apiClient.adminUpdateUserStatus(userId, active, "Updated via Administration Console"),
    onSuccess: () => {
      setActionError(null);
      qc.invalidateQueries({ queryKey: ["admin", "users"] });
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : "Failed to update status"),
  });

  const roleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: RoleCode }) =>
      apiClient.adminUpdateUserRoles(userId, [role], "Role updated via Administration Console"),
    onSuccess: () => {
      setActionError(null);
      qc.invalidateQueries({ queryKey: ["admin", "users"] });
    },
    onError: (err) => setActionError(err instanceof Error ? err.message : "Failed to update role"),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center rounded-full bg-blue-50 border border-blue-200 px-2.5 py-0.5 text-xs font-medium text-blue-700 mb-1.5">
            ADMINISTRATOR
          </span>
          <h1 className="text-2xl font-bold text-[#0B1F3A]">Administration Console</h1>
          <p className="text-sm text-slate-600">
            Manage users, role assignments, dispute reason codes, SLA rules, and system settings.
          </p>
        </div>

        <Link
          to="/audit-logs"
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <ScrollText className="h-4 w-4" />
          View Audit Logs
        </Link>
      </div>

      {actionError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {actionError}
        </div>
      )}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ["users", "User & Role Management", Users],
            ["reason-codes", "Reason Code Configuration", ShieldCheck],
            ["sla", "SLA Configuration", Settings],
            ["system", "System Configuration", Settings],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
              tab === id
                ? "bg-[#0B1F3A] text-white"
                : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {tab === "users" && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          {usersQuery.isLoading ? (
            <div className="p-8 text-center text-sm text-slate-500">Loading users...</div>
          ) : usersQuery.isError ? (
            <div className="p-8 text-center text-sm text-rose-600">Failed to load users.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50 border-b border-slate-200 text-left text-xs font-semibold text-slate-600">
                  <tr>
                    <th className="px-4 py-3">User</th>
                    <th className="px-4 py-3">Assigned Roles</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Role Assignment</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(usersQuery.data ?? []).map((u) => {
                    const selectedRole = roleDrafts[u.id] ?? u.roles[0] ?? "CARDHOLDER";
                    return (
                      <tr key={u.id}>
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-900">{u.full_name}</div>
                          <div className="text-xs text-slate-500">{u.email}</div>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex flex-wrap gap-1">
                            {u.roles.map((r) => (
                              <span
                                key={r}
                                className="inline-flex rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700"
                              >
                                {r}
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                              u.is_active
                                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                : "bg-rose-50 text-rose-700 border border-rose-200"
                            }`}
                          >
                            {u.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-2">
                            <select
                              aria-label={`Role for ${u.email}`}
                              value={selectedRole}
                              onChange={(e) =>
                                setRoleDrafts((prev) => ({
                                  ...prev,
                                  [u.id]: e.target.value as RoleCode,
                                }))
                              }
                              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
                            >
                              {ALL_ROLES.map((r) => (
                                <option key={r} value={r}>
                                  {r}
                                </option>
                              ))}
                            </select>
                            <button
                              type="button"
                              onClick={() =>
                                roleMutation.mutate({ userId: u.id, role: selectedRole })
                              }
                              className="rounded-lg bg-[#0B1F3A] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#123A63]"
                            >
                              Save Role
                            </button>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() =>
                              statusMutation.mutate({ userId: u.id, active: !u.is_active })
                            }
                            className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            {u.is_active ? "Deactivate" : "Activate"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "reason-codes" && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          {reasonCodesQuery.isLoading ? (
            <div className="p-8 text-center text-sm text-slate-500">Loading reason codes...</div>
          ) : (
            <table className="min-w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-left text-xs font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Display Name</th>
                  <th className="px-4 py-3">Default SLA (Days)</th>
                  <th className="px-4 py-3">Provisional Credit</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(reasonCodesQuery.data ?? []).map((rc) => (
                  <tr key={rc.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#0B1F3A]">
                      {rc.code}
                    </td>
                    <td className="px-4 py-3">{rc.display_name}</td>
                    <td className="px-4 py-3">{rc.default_sla_days}</td>
                    <td className="px-4 py-3">
                      {rc.provisional_credit_eligible ? "Eligible" : "Not Eligible"}
                    </td>
                    <td className="px-4 py-3">{rc.is_active ? "Active" : "Inactive"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "sla" && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          {slaConfigsQuery.isLoading ? (
            <div className="p-8 text-center text-sm text-slate-500">Loading SLA configurations...</div>
          ) : (
            <table className="min-w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-left text-xs font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-3">Reason Code</th>
                  <th className="px-4 py-3">SLA Duration (Hours)</th>
                  <th className="px-4 py-3">Warning Threshold (Hours)</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(slaConfigsQuery.data ?? []).map((cfg) => (
                  <tr key={cfg.id}>
                    <td className="px-4 py-3 font-medium">
                      {cfg.reason_display_name} ({cfg.reason_code})
                    </td>
                    <td className="px-4 py-3">{cfg.sla_duration_hours}h</td>
                    <td className="px-4 py-3">{cfg.warning_threshold_hours}h</td>
                    <td className="px-4 py-3">{cfg.is_active ? "Active" : "Inactive"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "system" && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
          <h2 className="text-base font-semibold text-[#0B1F3A]">System Configuration</h2>
          {systemInfoQuery.isLoading ? (
            <p className="text-sm text-slate-500">Loading system info...</p>
          ) : systemInfoQuery.data ? (
            <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              <div className="rounded-lg border border-slate-200 p-3">
                <dt className="text-xs text-slate-500">Environment</dt>
                <dd className="font-semibold text-slate-900">{systemInfoQuery.data.app_env}</dd>
              </div>
              <div className="rounded-lg border border-slate-200 p-3">
                <dt className="text-xs text-slate-500">Write-Off Approval Threshold</dt>
                <dd className="font-semibold text-slate-900">
                  USD {systemInfoQuery.data.write_off_approval_threshold}
                </dd>
              </div>
              <div className="rounded-lg border border-slate-200 p-3">
                <dt className="text-xs text-slate-500">Access / Refresh Lifetime</dt>
                <dd className="font-semibold text-slate-900">
                  {systemInfoQuery.data.access_token_expire_minutes}m /{" "}
                  {systemInfoQuery.data.refresh_token_expire_days}d
                </dd>
              </div>
              <div className="rounded-lg border border-slate-200 p-3">
                <dt className="text-xs text-slate-500">External Integrations Mode</dt>
                <dd className="font-semibold text-slate-900">
                  Simulated (Card Mgmt, Network, Email, SMS)
                </dd>
              </div>
            </dl>
          ) : null}
        </div>
      )}
    </div>
  );
}
