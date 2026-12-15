import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Clock, FileText } from "lucide-react";
import { DisputeStatusBadge } from "@/components/portal/DisputeStatusBadge";
import { ProvisionalCreditStatusCard } from "@/components/financial/ProvisionalCreditStatusCard";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function DisputeDetailsPage() {
  const { disputeId = "" } = useParams();

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["dispute", disputeId],
    queryFn: () => apiClient.getDispute(disputeId),
    enabled: Boolean(disputeId),
  });

  const creditQuery = useQuery({
    queryKey: ["dispute-credit", disputeId],
    queryFn: () => apiClient.getDisputeCredit(disputeId),
    enabled: Boolean(disputeId),
  });

  if (isLoading) return <LoadingState message="Loading dispute details..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof ApiError ? error.message : "Failed to load dispute."}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <Link
        to="/cardholder/disputes"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-[#123A63] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to My Disputes
      </Link>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="font-mono text-xs text-slate-500">{data.case_reference}</p>
            <h1 className="text-xl font-semibold text-[#0B1F3A]">{data.merchant_name}</h1>
            <p className="text-sm text-slate-600">{data.reason_display_name}</p>
          </div>
          <div className="text-right space-y-1">
            <p className="text-2xl font-semibold text-[#0B1F3A]">
              {data.currency} {Number(data.dispute_amount).toFixed(2)}
            </p>
            <DisputeStatusBadge status={data.status} />
          </div>
        </div>

        <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4 border-t border-slate-100 pt-4 text-sm">
          <div>
            <dt className="text-xs uppercase text-slate-500">Card</dt>
            <dd className="font-mono font-medium">•••• {data.card_last_four}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Submitted</dt>
            <dd className="font-medium">{new Date(data.created_at).toLocaleString()}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">SLA Due</dt>
            <dd className="font-medium">
              {data.sla_due_at ? new Date(data.sla_due_at).toLocaleDateString() : "—"}
            </dd>
          </div>
        </dl>

        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Description
          </h2>
          <p className="mt-1 text-sm text-slate-800">{data.description}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-[#0B1F3A]" />
            <h2 className="text-base font-semibold text-[#0B1F3A]">Submitted Evidence</h2>
          </div>
          {data.evidences.length === 0 ? (
            <p className="text-sm text-slate-500">No evidence files attached.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {data.evidences.map((ev) => (
                <li key={ev.id} className="py-2.5 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-medium text-slate-800">{ev.file_name}</p>
                    <p className="text-xs text-slate-500">
                      {ev.evidence_type ?? "SUPPORTING"} • {(ev.file_size_bytes / 1024).toFixed(1)} KB
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-[#0B1F3A]" />
            <h2 className="text-base font-semibold text-[#0B1F3A]">Case Timeline</h2>
          </div>
          <ol className="space-y-3 text-sm">
            {data.timeline.map((item) => (
              <li key={item.id} className="border-l-2 border-[#0B1F3A] pl-3">
                <p className="font-medium text-[#0B1F3A]">{item.action_type}</p>
                <p className="text-slate-600">{item.description}</p>
                <p className="text-xs text-slate-400">
                  {new Date(item.created_at).toLocaleString()}
                </p>
              </li>
            ))}
          </ol>
        </section>
      </div>

      {creditQuery.data && (
        <ProvisionalCreditStatusCard credit={creditQuery.data} isAnalystView={false} />
      )}
    </div>
  );
}
