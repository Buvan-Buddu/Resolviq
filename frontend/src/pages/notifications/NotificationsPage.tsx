import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck, ShieldAlert } from "lucide-react";
import { apiClient } from "@/services/api";
import type { NotificationCategory } from "@/types/phase7";

const CATEGORIES: Array<{ value: string; label: string }> = [
  { value: "", label: "All Categories" },
  { value: "DISPUTE", label: "Disputes" },
  { value: "FINANCIAL", label: "Financial" },
  { value: "SLA", label: "SLA" },
  { value: "APPROVAL", label: "Approvals" },
  { value: "SECURITY", label: "Security" },
  { value: "SYSTEM", label: "System" },
];

export function NotificationsPage() {
  const [category, setCategory] = useState("");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const qc = useQueryClient();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["notifications", "list", category, unreadOnly],
    queryFn: () =>
      apiClient.getNotifications({
        category: category || undefined,
        unread_only: unreadOnly,
        page: 1,
        page_size: 50,
      }),
  });

  const { data: prefs } = useQuery({
    queryKey: ["notifications", "preferences"],
    queryFn: () => apiClient.getNotificationPreferences(),
  });

  const markRead = useMutation({
    mutationFn: (id: string) => apiClient.markNotificationRead(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const markAllRead = useMutation({
    mutationFn: () => apiClient.markAllNotificationsRead(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const updatePrefs = useMutation({
    mutationFn: (payload: {
      in_app_enabled?: boolean;
      email_enabled?: boolean;
      sms_enabled?: boolean;
      category_preferences?: Record<string, boolean>;
    }) => apiClient.updateNotificationPreferences(payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications", "preferences"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#0B1F3A]">Notification Center</h1>
          <p className="text-sm text-slate-600">
            Track dispute, financial, SLA, and approval updates in real time.
          </p>
        </div>
        <button
          type="button"
          onClick={() => markAllRead.mutate()}
          disabled={markAllRead.isPending || (data?.unread_count ?? 0) === 0}
          className="inline-flex items-center gap-2 rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
        >
          <CheckCheck className="h-4 w-4" />
          Mark all as read ({data?.unread_count ?? 0})
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <select
          aria-label="Filter by category"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          {CATEGORIES.map((c) => (
            <option key={c.value || "ALL"} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>

        <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={unreadOnly}
            onChange={(e) => setUnreadOnly(e.target.checked)}
            className="rounded border-slate-300"
          />
          Unread only
        </label>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 divide-y divide-slate-100">
        {isLoading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading notifications...</div>
        ) : isError ? (
          <div className="p-8 text-center text-sm text-red-600">Failed to load notifications.</div>
        ) : !data || data.items.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            <Bell className="h-8 w-8 mx-auto mb-2 text-slate-400" />
            No notifications match your current filters.
          </div>
        ) : (
          data.items.map((n) => (
            <div
              key={n.id}
              className={`p-4 flex items-start justify-between gap-4 ${
                n.read_at ? "bg-white" : "bg-blue-50/40"
              }`}
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                    {n.category}
                  </span>
                  <span className="text-sm font-semibold text-slate-900">{n.title}</span>
                  {!n.read_at && (
                    <span className="h-2 w-2 rounded-full bg-blue-600" aria-label="Unread" />
                  )}
                </div>
                <p className="text-sm text-slate-600">{n.message}</p>
                <p className="text-xs text-slate-400">
                  {new Date(n.created_at).toLocaleString()} · Channel: {n.channel} · Status:{" "}
                  {n.delivery_status}
                </p>
              </div>
              {!n.read_at && (
                <button
                  type="button"
                  onClick={() => markRead.mutate(n.id)}
                  className="shrink-0 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Mark read
                </button>
              )}
            </div>
          ))
        )}
      </div>

      {prefs && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-[#0B1F3A]">Notification Preferences</h2>
              <p className="text-xs text-slate-500">
                Email & SMS channels use simulated development adapters when no external provider is configured.
              </p>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-1 text-xs font-medium text-amber-800">
              <ShieldAlert className="h-3.5 w-3.5" />
              Security & Financial alerts are always enabled
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {(
              [
                ["in_app_enabled", "In-App Notifications"],
                ["email_enabled", "Email Notifications (Simulated)"],
                ["sms_enabled", "SMS Notifications (Simulated)"],
              ] as const
            ).map(([field, label]) => (
              <label
                key={field}
                className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-sm"
              >
                <span>{label}</span>
                <input
                  type="checkbox"
                  checked={prefs[field]}
                  onChange={(e) => updatePrefs.mutate({ [field]: e.target.checked })}
                />
              </label>
            ))}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-2">
            {(["DISPUTE", "SLA", "APPROVAL", "SYSTEM", "FINANCIAL", "SECURITY"] as NotificationCategory[]).map(
              (cat) => {
                const isProtected = prefs.protected_categories.includes(cat);
                const enabled = isProtected ? true : prefs.category_preferences[cat] ?? true;
                return (
                  <label
                    key={cat}
                    className={`flex items-center justify-between rounded-lg border p-2.5 text-xs ${
                      isProtected ? "bg-slate-50 border-slate-200 text-slate-500" : "border-slate-200"
                    }`}
                  >
                    <span>
                      {cat} {isProtected ? "(Protected)" : ""}
                    </span>
                    <input
                      type="checkbox"
                      disabled={isProtected}
                      checked={enabled}
                      onChange={(e) =>
                        updatePrefs.mutate({
                          category_preferences: { [cat]: e.target.checked },
                        })
                      }
                    />
                  </label>
                );
              },
            )}
          </div>
        </div>
      )}
    </div>
  );
}
