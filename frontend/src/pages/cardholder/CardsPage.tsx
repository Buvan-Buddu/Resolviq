import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { CreditCard } from "lucide-react";
import { CardDisplay } from "@/components/portal/CardDisplay";
import { EmptyState } from "@/components/portal/EmptyState";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function CardsPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["cards"],
    queryFn: apiClient.listCards,
  });

  if (isLoading) return <LoadingState message="Loading registered cards..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof ApiError ? error.message : "Failed to load cards."}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#0B1F3A]">My Cards</h1>
        <p className="mt-1 text-sm text-slate-600">
          Registered payment cards linked to your cardholder profile.
        </p>
      </div>

      {data.length === 0 ? (
        <EmptyState
          icon={CreditCard}
          title="No cards registered"
          description="No payment cards are currently linked to your profile."
        />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {data.map((card) => (
            <Link key={card.id} to={`/cardholder/cards/${card.id}`} className="block group">
              <div className="transition-transform group-hover:-translate-y-0.5">
                <CardDisplay card={card} />
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
