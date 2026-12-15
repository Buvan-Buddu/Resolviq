import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  ArrowLeftRight,
  CheckCircle2,
  CreditCard,
  FileWarning,
  PlusCircle,
  ShieldCheck,
} from "lucide-react";
import { DashboardStatCard } from "@/components/portal/DashboardStatCard";
import { DisputeStatusBadge } from "@/components/portal/DisputeStatusBadge";
import { EligibilityBadge } from "@/components/portal/EligibilityBadge";
import { EmptyState } from "@/components/portal/EmptyState";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function CardholderDashboardPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["cardholder-dashboard"],
    queryFn: apiClient.getCardholderDashboard,
  });

  if (isLoading) return <LoadingState message="Loading your account overview..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof ApiError ? error.message : "Failed to load dashboard."}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#0B1F3A]">
            Welcome back, {data.full_name}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Monitor your registered cards, posted transactions, and active dispute cases.
          </p>
        </div>

        <Link
          to="/cardholder/disputes/new"
          className="inline-flex items-center gap-2 rounded-lg bg-[#0B1F3A] px-4 py-2.5 text-sm font-medium text-white hover:bg-[#123A63]"
        >
          <PlusCircle className="h-4 w-4" />
          Raise a Dispute
        </Link>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <DashboardStatCard label="Registered Cards" value={data.total_cards} icon={CreditCard} />
        <DashboardStatCard
          label="Recent Transactions"
          value={data.total_recent_transactions}
          icon={ArrowLeftRight}
          accent="slate"
        />
        <DashboardStatCard
          label="Eligible to Dispute"
          value={data.eligible_transactions}
          icon={ShieldCheck}
          accent="emerald"
        />
        <DashboardStatCard
          label="Open Disputes"
          value={data.open_disputes}
          icon={FileWarning}
          accent="amber"
        />
        <DashboardStatCard
          label="Resolved Disputes"
          value={data.resolved_disputes}
          icon={CheckCircle2}
          accent="emerald"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-[#0B1F3A]">Recent Transactions</h2>
            <Link
              to="/cardholder/transactions"
              className="text-xs font-medium text-[#123A63] hover:underline"
            >
              View all
            </Link>
          </div>

          {data.recent_transactions.length === 0 ? (
            <EmptyState
              icon={ArrowLeftRight}
              title="No transactions yet"
              description="Posted transactions on your registered cards will appear here."
            />
          ) : (
            <ul className="divide-y divide-slate-100">
              {data.recent_transactions.map((tx) => (
                <li key={tx.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <Link
                      to={`/cardholder/transactions/${tx.id}`}
                      className="text-sm font-medium text-[#0B1F3A] hover:underline truncate block"
                    >
                      {tx.merchant_name}
                    </Link>
                    <p className="text-xs text-slate-500">
                      •••• {tx.card_last_four} • {new Date(tx.posting_date).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="text-right shrink-0 space-y-1">
                    <p className="text-sm font-semibold text-slate-900">
                      {tx.currency} {Number(tx.amount).toFixed(2)}
                    </p>
                    <EligibilityBadge eligible={tx.eligible} reason={tx.eligibility_reason} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-[#0B1F3A]">Recent Disputes</h2>
            <Link
              to="/cardholder/disputes"
              className="text-xs font-medium text-[#123A63] hover:underline"
            >
              View all
            </Link>
          </div>

          {data.recent_disputes.length === 0 ? (
            <EmptyState
              icon={FileWarning}
              title="No disputes submitted"
              description="If you spot an unauthorized or incorrect charge, you can raise a dispute."
            />
          ) : (
            <ul className="divide-y divide-slate-100">
              {data.recent_disputes.map((d) => (
                <li key={d.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <Link
                      to={`/cardholder/disputes/${d.id}`}
                      className="text-sm font-medium text-[#0B1F3A] hover:underline block"
                    >
                      {d.case_reference} — {d.merchant_name}
                    </Link>
                    <p className="text-xs text-slate-500">{d.reason_display_name}</p>
                  </div>
                  <div className="text-right shrink-0 space-y-1">
                    <p className="text-sm font-semibold text-slate-900">
                      {d.currency} {Number(d.dispute_amount).toFixed(2)}
                    </p>
                    <DisputeStatusBadge status={d.status} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
