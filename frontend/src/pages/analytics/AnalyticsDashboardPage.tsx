import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiClient } from "@/services/api";

export function AnalyticsDashboardPage() {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const { data, isLoading, isError } = useQuery({
    queryKey: ["analytics", "overview", startDate, endDate],
    queryFn: () =>
      apiClient.getAnalyticsOverview({
        start_date: startDate ? `${startDate}T00:00:00Z` : undefined,
        end_date: endDate ? `${endDate}T23:59:59Z` : undefined,
      }),
  });

  if (isLoading) {
    return <div className="p-8 text-center text-sm text-slate-500">Loading analytics...</div>;
  }
  if (isError || !data) {
    return (
      <div className="p-8 text-center text-sm text-red-600">
        Failed to load analytics overview.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#0B1F3A]">Analytics & Performance</h1>
          <p className="text-sm text-slate-600">
            Real-time dispute, SLA, financial, and workforce metrics from PostgreSQL.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <input
            type="date"
            aria-label="Start date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          />
          <input
            type="date"
            aria-label="End date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <p className="text-xs text-slate-500 font-medium">Total Disputes</p>
          <p className="text-2xl font-bold text-[#0B1F3A] mt-1">{data.disputes.total_disputes}</p>
          <p className="text-xs text-slate-500 mt-1">
            {data.disputes.open_disputes} open · {data.disputes.closed_disputes} closed
          </p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <p className="text-xs text-slate-500 font-medium">SLA Compliance</p>
          <p className="text-2xl font-bold text-emerald-700 mt-1">
            {data.sla.sla_compliance_percentage}%
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {data.sla.at_risk_cases} at risk · {data.sla.breached_cases} breached
          </p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <p className="text-xs text-slate-500 font-medium">Provisional Credits Posted</p>
          <p className="text-2xl font-bold text-[#123A63] mt-1">
            ${data.financial.total_posted_amount}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {data.financial.credits_posted} posted · {data.financial.credits_reversed} reversed
          </p>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <p className="text-xs text-slate-500 font-medium">Approved Write-Offs</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">
            ${data.financial.total_write_off_amount}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {data.financial.reconciliation_mismatches} reconciliation mismatches
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5">
          <h2 className="text-sm font-semibold text-[#0B1F3A] mb-4">Disputes by Reason Code</h2>
          {data.disputes.by_reason_code.length === 0 ? (
            <p className="text-xs text-slate-500 py-12 text-center">No dispute data available.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.disputes.by_reason_code}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="key" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0B1F3A" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5">
          <h2 className="text-sm font-semibold text-[#0B1F3A] mb-4">Dispute Volume Trend</h2>
          {data.disputes.by_date.length === 0 ? (
            <p className="text-xs text-slate-500 py-12 text-center">No trend data available.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.disputes.by_date}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Line type="monotone" dataKey="count" stroke="#123A63" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5">
        <h2 className="text-sm font-semibold text-[#0B1F3A] mb-3">Analyst Workload Distribution</h2>
        {data.workforce.analyst_workloads.length === 0 ? (
          <p className="text-xs text-slate-500">No assigned analyst cases in selected range.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs text-slate-500">
                  <th className="py-2 pr-4">Analyst</th>
                  <th className="py-2 pr-4">Open Cases</th>
                  <th className="py-2 pr-4">Resolved Cases</th>
                  <th className="py-2">Avg Handling (hrs)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.workforce.analyst_workloads.map((w) => (
                  <tr key={w.analyst_id}>
                    <td className="py-2 pr-4 font-medium text-slate-900">{w.analyst_name}</td>
                    <td className="py-2 pr-4">{w.assigned_open_cases}</td>
                    <td className="py-2 pr-4">{w.resolved_cases}</td>
                    <td className="py-2">{w.avg_handling_hours ?? "—"}</td>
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
