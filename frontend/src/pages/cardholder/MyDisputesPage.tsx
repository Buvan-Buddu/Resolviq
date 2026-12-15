import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { FileWarning, PlusCircle } from "lucide-react";
import { DisputeStatusBadge } from "@/components/portal/DisputeStatusBadge";
import { EmptyState } from "@/components/portal/EmptyState";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function MyDisputesPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["my-disputes"],
    queryFn: apiClient.listDisputes,
  });

  if (isLoading) return <LoadingState message="Loading your dispute cases..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof ApiError ? error.message : "Failed to load disputes."}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#0B1F3A]">My Disputes</h1>
          <p className="mt-1 text-sm text-slate-600">
            Track the status and SLA progress of your submitted dispute cases.
          </p>
        </div>

        <Link
          to="/cardholder/disputes/new"
          className="inline-flex items-center gap-2 rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63]"
        >
          <PlusCircle className="h-4 w-4" />
          Raise a Dispute
        </Link>
      </div>

      {data.length === 0 ? (
        <EmptyState
          icon={FileWarning}
          title="No disputes found"
          description="You have not submitted any dispute cases yet."
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-600">
              <tr>
                <th className="px-4 py-3">Case Reference</th>
                <th className="px-4 py-3">Merchant</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">Amount</th>
                <th className="px-4 py-3">Submitted</th>
                <th className="px-4 py-3">SLA Due</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.map((d) => (
                <tr key={d.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-mono font-semibold text-[#0B1F3A]">
                    <Link to={`/cardholder/disputes/${d.id}`} className="hover:underline">
                      {d.case_reference}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-slate-900">{d.merchant_name}</td>
                  <td className="px-4 py-3 text-slate-600">{d.reason_display_name}</td>
                  <td className="px-4 py-3 font-medium">
                    {d.currency} {Number(d.dispute_amount).toFixed(2)}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {new Date(d.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {d.sla_due_at ? new Date(d.sla_due_at).toLocaleDateString() : "—"}
                  </td>
                  <td className="px-4 py-3">
                    <DisputeStatusBadge status={d.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
