import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { CardDisplay } from "@/components/portal/CardDisplay";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function CardDetailsPage() {
  const { cardId = "" } = useParams();

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["card", cardId],
    queryFn: () => apiClient.getCard(cardId),
    enabled: Boolean(cardId),
  });

  if (isLoading) return <LoadingState message="Loading card details..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof ApiError ? error.message : "Failed to load card."}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <Link
        to="/cardholder/cards"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-[#123A63] hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Cards
      </Link>

      <CardDisplay card={data} />

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h2 className="text-base font-semibold text-[#0B1F3A]">Card Metadata</h2>
        <dl className="mt-4 grid grid-cols-2 gap-4 text-sm">
          <div>
            <dt className="text-xs uppercase text-slate-500">Masked Number</dt>
            <dd className="font-mono font-medium text-slate-900">{data.masked_pan}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Last Four</dt>
            <dd className="font-mono font-medium text-slate-900">{data.last_four}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Type</dt>
            <dd className="font-medium text-slate-900">{data.card_type}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-slate-500">Status</dt>
            <dd className="font-medium text-slate-900">{data.status}</dd>
          </div>
        </dl>

        <div className="mt-6">
          <Link
            to={`/cardholder/transactions?card_id=${data.id}`}
            className="inline-flex items-center rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63]"
          >
            View Card Transactions
          </Link>
        </div>
      </div>
    </div>
  );
}
