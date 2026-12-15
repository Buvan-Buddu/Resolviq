import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { CaseDetailsPanel } from "@/components/analyst/CaseDetailsPanel";
import { CaseTimeline } from "@/components/analyst/CaseTimeline";
import { EvidenceViewer } from "@/components/analyst/EvidenceViewer";
import { TransactionSummary } from "@/components/analyst/TransactionSummary";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function AnalystCaseDetailsPage() {
  const { caseId = "" } = useParams();

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["analyst-case", caseId],
    queryFn: () => apiClient.getAnalystCaseDetail(caseId),
    enabled: Boolean(caseId),
  });

  if (isLoading) return <LoadingState message="Loading case details..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof ApiError ? error.message : "Failed to load case."}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link
          to="/analyst/cases"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-[#123A63] hover:underline"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Case Queue
        </Link>

        <Link
          to={`/analyst/cases/${data.id}/investigate`}
          className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63]"
        >
          Open Investigation Workspace
        </Link>
      </div>

      <CaseDetailsPanel detail={data} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <TransactionSummary detail={data} />
        <EvidenceViewer caseId={data.id} evidences={data.evidences} />
      </div>

      <CaseTimeline timeline={data.timeline} />
    </div>
  );
}
