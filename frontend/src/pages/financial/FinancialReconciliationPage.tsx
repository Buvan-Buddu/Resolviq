import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, AlertTriangle, RefreshCw } from "lucide-react";
import { FinancialLedgerTable } from "@/components/financial/FinancialLedgerTable";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function FinancialReconciliationPage() {
  const recQuery = useQuery({
    queryKey: ["financial-reconciliation"],
    queryFn: apiClient.getFinancialReconciliation,
  });

  const ledgerQuery = useQuery({
    queryKey: ["credit-ledger"],
    queryFn: apiClient.listCreditLedger,
  });

  if (recQuery.isLoading || ledgerQuery.isLoading) {
    return <LoadingState message="Running financial reconciliation..." />;
  }
  if (recQuery.isError || !recQuery.data) {
    return (
      <ErrorState
        message={
          recQuery.error instanceof ApiError
            ? recQuery.error.message
            : "Failed to run reconciliation."
        }
        onRetry={() => void recQuery.refetch()}
      />
    );
  }

  const rec = recQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#0B1F3A]">Financial Reconciliation</h1>
          <p className="mt-1 text-sm text-slate-600">
            Compare provisional credit records against the append-only credit ledger.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            void recQuery.refetch();
            void ledgerQuery.refetch();
          }}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-4 w-4" />
          Reconcile Now
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-xs uppercase text-slate-500">Credits Checked</p>
          <p className="mt-1 text-2xl font-semibold text-[#0B1F3A]">{rec.total_credits_checked}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-xs uppercase text-slate-500">Ledger Entries</p>
          <p className="mt-1 text-2xl font-semibold text-[#0B1F3A]">
            {rec.total_ledger_entries_checked}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-xs uppercase text-slate-500">Consistent</p>
          <p className="mt-1 text-2xl font-semibold text-emerald-700">{rec.consistent_count}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-xs uppercase text-slate-500">Mismatches</p>
          <p className="mt-1 text-2xl font-semibold text-rose-700">{rec.mismatch_count}</p>
        </div>
      </div>

      {rec.mismatch_count === 0 ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 flex items-center gap-2.5 text-sm text-emerald-800">
          <CheckCircle2 className="h-5 w-5 text-emerald-600" />
          All provisional credits match append-only ledger entries.
        </div>
      ) : (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 space-y-2 text-sm text-rose-900">
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="h-5 w-5 text-rose-600" />
            Discrepancies Flagged ({rec.mismatch_count})
          </div>
          <ul className="list-disc pl-5 space-y-1 text-xs">
            {rec.mismatches.map((m) => (
              <li key={`${m.credit_id}-${m.issue_type}`}>
                <strong>{m.issue_type}:</strong> {m.details}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="space-y-3">
        <h2 className="text-base font-semibold text-[#0B1F3A]">Append-Only Credit Ledger</h2>
        <FinancialLedgerTable entries={ledgerQuery.data ?? []} />
      </div>
    </div>
  );
}
