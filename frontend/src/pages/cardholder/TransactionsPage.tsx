import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { ArrowLeftRight } from "lucide-react";
import { EmptyState } from "@/components/portal/EmptyState";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import {
  TransactionFilters,
  type TransactionFilterValues,
} from "@/components/portal/TransactionFilters";
import { TransactionTable } from "@/components/portal/TransactionTable";
import { apiClient, ApiError } from "@/services/api";

const INITIAL_FILTERS: TransactionFilterValues = {
  merchant: "",
  card_id: "",
  date_from: "",
  date_to: "",
  min_amount: "",
  max_amount: "",
  sort_by: "posting_date",
  sort_order: "desc",
};

export function TransactionsPage() {
  const [searchParams] = useSearchParams();
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<TransactionFilterValues>({
    ...INITIAL_FILTERS,
    card_id: searchParams.get("card_id") ?? "",
  });

  const cardsQuery = useQuery({
    queryKey: ["cards"],
    queryFn: apiClient.listCards,
  });

  const txQuery = useQuery({
    queryKey: ["transactions", filters, page],
    queryFn: () =>
      apiClient.listTransactions({
        merchant: filters.merchant || undefined,
        card_id: filters.card_id || undefined,
        date_from: filters.date_from ? `${filters.date_from}T00:00:00Z` : undefined,
        date_to: filters.date_to ? `${filters.date_to}T23:59:59Z` : undefined,
        min_amount: filters.min_amount || undefined,
        max_amount: filters.max_amount || undefined,
        sort_by: filters.sort_by,
        sort_order: filters.sort_order,
        page,
        page_size: 10,
      }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#0B1F3A]">Transactions</h1>
        <p className="mt-1 text-sm text-slate-600">
          Search, filter, and check 120-day dispute eligibility across your card transactions.
        </p>
      </div>

      <TransactionFilters
        values={filters}
        cards={cardsQuery.data ?? []}
        onChange={(next) => {
          setFilters(next);
          setPage(1);
        }}
        onReset={() => {
          setFilters(INITIAL_FILTERS);
          setPage(1);
        }}
      />

      {txQuery.isLoading ? (
        <LoadingState message="Loading transactions..." />
      ) : txQuery.isError || !txQuery.data ? (
        <ErrorState
          message={
            txQuery.error instanceof ApiError
              ? txQuery.error.message
              : "Failed to load transactions."
          }
          onRetry={() => void txQuery.refetch()}
        />
      ) : txQuery.data.items.length === 0 ? (
        <EmptyState
          icon={ArrowLeftRight}
          title="No matching transactions"
          description="Try adjusting your search or filter criteria."
        />
      ) : (
        <>
          <TransactionTable transactions={txQuery.data.items} />
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>
              Page {txQuery.data.page} of {txQuery.data.total_pages} ({txQuery.data.total} total)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= txQuery.data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
