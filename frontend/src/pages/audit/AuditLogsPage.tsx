import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { apiClient } from "@/services/api";

export function AuditLogsPage() {
  const [action, setAction] = useState("");
  const [entityType, setEntityType] = useState("");
  const [startDate, setStartDate] = useState("");

  const { data, isLoading, isError } = useQuery({
    queryKey: ["audit-logs", action, entityType, startDate],
    queryFn: () =>
      apiClient.getAuditLogs({
        action: action || undefined,
        entity_type: entityType || undefined,
        start_date: startDate ? `${startDate}T00:00:00Z` : undefined,
        page: "1",
        page_size: "50",
      }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#0B1F3A]">Immutable Audit Activity</h1>
        <p className="text-sm text-slate-600">
          Security, financial, approval, SLA escalation, and CSV export audit trail.
        </p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <input
          type="text"
          aria-label="Filter by action"
          placeholder="Action (e.g. REPORT_EXPORTED)"
          value={action}
          onChange={(e) => setAction(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          type="text"
          aria-label="Filter by entity type"
          placeholder="Entity type (e.g. dispute_case, report)"
          value={entityType}
          onChange={(e) => setEntityType(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          type="date"
          aria-label="Audit Start Date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        {isLoading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading audit logs...</div>
        ) : isError ? (
          <div className="p-8 text-center text-sm text-red-600">Failed to load audit logs.</div>
        ) : !data || data.items.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            <ShieldCheck className="h-8 w-8 mx-auto mb-2 text-slate-400" />
            No audit records match the current filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5 text-left font-semibold text-slate-700">Timestamp</th>
                  <th className="px-4 py-2.5 text-left font-semibold text-slate-700">Actor</th>
                  <th className="px-4 py-2.5 text-left font-semibold text-slate-700">Action</th>
                  <th className="px-4 py-2.5 text-left font-semibold text-slate-700">Entity Type</th>
                  <th className="px-4 py-2.5 text-left font-semibold text-slate-700">Entity ID</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-2 whitespace-nowrap text-slate-600">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2 whitespace-nowrap text-slate-900">
                      {item.actor_email ?? "system"}
                    </td>
                    <td className="px-4 py-2 whitespace-nowrap font-mono font-semibold text-[#0B1F3A]">
                      {item.action}
                    </td>
                    <td className="px-4 py-2 whitespace-nowrap text-slate-700">
                      {item.entity_type}
                    </td>
                    <td className="px-4 py-2 whitespace-nowrap font-mono text-slate-500">
                      {item.entity_id}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
