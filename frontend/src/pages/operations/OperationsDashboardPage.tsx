import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { OperationsStatsGrid } from "@/components/operations/OperationsStatsGrid";
import { TeamPerformanceChart } from "@/components/operations/TeamPerformanceChart";
import { WriteOffSummary } from "@/components/operations/WriteOffSummary";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function OperationsDashboardPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [reasonCode, setReasonCode] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["operations-dashboard", statusFilter, reasonCode, dateFrom, dateTo],
    queryFn: () =>
      apiClient.getOperationsDashboard({
        status: statusFilter || undefined,
        reason_code: reasonCode || undefined,
        date_from: dateFrom ? `${dateFrom}T00:00:00Z` : undefined,
        date_to: dateTo ? `${dateTo}T23:59:59Z` : undefined,
      }),
  });

  if (isLoading) return <LoadingState message="Loading operations metrics..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={
          error instanceof ApiError ? error.message : "Failed to load operations dashboard."
        }
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#0B1F3A]">Operations Management Dashboard</h1>
        <p className="mt-1 text-sm text-slate-600">
          Organization-level dispute volume, SLA compliance, and financial totals.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs grid grid-cols-1 sm:grid-cols-4 gap-3">
        <select
          aria-label="Filter operations by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="SUBMITTED">Submitted</option>
          <option value="UNDER_REVIEW">Under Review</option>
          <option value="INFO_REQUESTED">Info Requested</option>
          <option value="CHARGEBACK_RAISED">Chargeback Raised</option>
          <option value="RESOLVED">Resolved</option>
          <option value="CLOSED">Closed</option>
        </select>

        <select
          aria-label="Filter operations by reason code"
          value={reasonCode}
          onChange={(e) => setReasonCode(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
        >
          <option value="">All Reason Codes</option>
          <option value="FRAUD">Fraud</option>
          <option value="DUPLICATE">Duplicate</option>
          <option value="GOODS_NOT_RECEIVED">Goods Not Received</option>
          <option value="DEFECTIVE_GOODS">Defective Goods</option>
          <option value="INCORRECT_AMOUNT">Incorrect Amount</option>
          <option value="CANCELLED_RECURRING">Cancelled Recurring</option>
        </select>

        <input
          aria-label="Operations from date"
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        />

        <input
          aria-label="Operations to date"
          type="date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        />
      </div>

      <OperationsStatsGrid data={data} />

      <WriteOffSummary
        writeOffTotal={data.write_off_total}
        provisionalCreditTotal={data.provisional_credit_total}
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <TeamPerformanceChart
          title="Disputes by Lifecycle Status"
          data={data.disputes_by_status.map((s) => ({ label: s.status, count: s.count }))}
        />
        <TeamPerformanceChart
          title="Disputes by Reason Code"
          data={data.disputes_by_reason_code.map((r) => ({
            label: r.reason_code,
            count: r.count,
          }))}
        />
      </div>
    </div>
  );
}
