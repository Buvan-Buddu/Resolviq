import { useQuery } from "@tanstack/react-query";
import { Inbox } from "lucide-react";
import { CaseQueueTable } from "@/components/analyst/CaseQueueTable";
import { EmptyState } from "@/components/portal/EmptyState";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function UnassignedCasesPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["unassigned-cases"],
    queryFn: apiClient.listUnassignedCases,
  });

  if (isLoading) return <LoadingState message="Loading unassigned cases..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof ApiError ? error.message : "Failed to load unassigned cases."}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#0B1F3A]">Unassigned Cases</h1>
        <p className="mt-1 text-sm text-slate-600">
          Cases awaiting analyst assignment, prioritized by SLA urgency.
        </p>
      </div>

      {data.length === 0 ? (
        <EmptyState
          icon={Inbox}
          title="No unassigned cases"
          description="All open cases are currently assigned to analysts."
        />
      ) : (
        <CaseQueueTable cases={data} />
      )}
    </div>
  );
}
