import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { EligibilityBadge } from "@/components/portal/EligibilityBadge";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function TransactionDetailsPage() {
  const { transactionId = "" } = useParams();

  const txQuery = useQuery({
    queryKey: ["transaction", transactionId],
    queryFn: () => apiClient.getTransaction(transactionId),
    enabled: Boolean(transactionId),
  });

  const eligQuery = useQuery({
    queryKey: ["transaction-eligibility", transactionId],
    queryFn: () => apiClient.getTransactionEligibility(transactionId),
    enabled: Boolean(transactionId),
  });

  if (txQuery.isLoading || eligQuery.isLoading) {
    return <LoadingState message="Loading transaction details..." />;
  }
  if (txQuery.isError || !txQuery.data) {
    return (
      <ErrorState
        message={
          txQuery.error instanceof ApiError
            ? txQuery.error.message
            : "Failed to load transaction."
        }
        onRetry={() => void txQuery.refetch()}
      />
    );
  }

  const tx = txQuery.data;
  const elig = eligQuery.data;

  return (
    <div className="space-y-6 max-w-3xl">
      <Link
        to="/cardholder/transactions"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-[#123A63] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Transactions
      </Link>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-xl font-semibold text-[#0B1F3A]">{tx.merchant_name}</h1>
            <p className="text-xs text-slate-500">Reference: {tx.external_tx_ref}</p>
          </div>
          <div className="text-right">
            <p className="text-2xl font-semibold text-[#0B1F3A]">
              {tx.currency} {Number(tx.amount).toFixed(2)}
            </p>
            <EligibilityBadge eligible={elig?.eligible ?? tx.eligible} />
          </div>
        </div>

        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 border-t border-slate-100 pt-4 text-sm">
          <div>
            <dt className="text-xs uppercase text-slate-500">Card</dt>
            <dd className="font-mono font-medium">•••• {tx.card_last_four}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Status</dt>
            <dd className="font-medium">{tx.status}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Transaction Date</dt>
            <dd className="font-medium">{new Date(tx.transaction_date).toLocaleString()}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Posting Date</dt>
            <dd className="font-medium">{new Date(tx.posting_date).toLocaleString()}</dd>
          </div>
        </dl>

        <div
          className={`rounded-lg border p-4 text-sm ${
            elig?.eligible
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-amber-200 bg-amber-50 text-amber-900"
          }`}
        >
          <p className="font-medium">Dispute Eligibility</p>
          <p className="mt-0.5">{elig?.reason ?? tx.eligibility_reason}</p>
        </div>

        {elig?.eligible && (
          <div>
            <Link
              to={`/cardholder/disputes/new?transaction_id=${tx.id}`}
              className="inline-flex items-center rounded-lg bg-[#0B1F3A] px-4 py-2.5 text-sm font-medium text-white hover:bg-[#123A63]"
            >
              Raise Dispute for This Transaction
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
