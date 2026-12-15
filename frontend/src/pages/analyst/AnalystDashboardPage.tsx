import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileWarning,
  Inbox,
  UserCheck,
} from "lucide-react";
import { AnalystStatCard } from "@/components/analyst/AnalystStatCard";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { useAuth } from "@/context/AuthContext";
import { apiClient, ApiError } from "@/services/api";

export function AnalystDashboardPage() {
  const { user } = useAuth();
  const isSupervisor = Boolean(
    user?.roles.includes("DISPUTE_SUPERVISOR") || user?.roles.includes("ADMINISTRATOR"),
  );

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["analyst-dashboard"],
    queryFn: () => apiClient.getAnalystDashboard(),
  });

  if (isLoading) return <LoadingState message="Loading analyst operations dashboard..." />;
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
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#0B1F3A]">
            {isSupervisor ? "Supervisor & Team Operations" : "Dispute Analyst Dashboard"}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Live queue metrics, SLA risk indicators, and investigation workload.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link
            to="/analyst/unassigned"
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Unassigned Queue
          </Link>
          <Link
            to="/analyst/cases"
            className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63]"
          >
            Open Case Queue
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <AnalystStatCard label="Open Cases" value={data.total_open_cases} icon={FileWarning} />
        <AnalystStatCard label="Assigned Cases" value={data.assigned_cases} icon={UserCheck} />
        <AnalystStatCard
          label="Unassigned Cases"
          value={data.unassigned_cases}
          icon={Inbox}
          accent="slate"
        />
        <AnalystStatCard
          label="Awaiting Info"
          value={data.awaiting_information_cases}
          icon={Clock}
          accent="amber"
        />
        <AnalystStatCard
          label="Nearing SLA Breach"
          value={data.nearing_sla_breach_cases}
          icon={AlertTriangle}
          accent="amber"
        />
        <AnalystStatCard
          label="Breached Cases"
          value={data.breached_cases}
          icon={AlertTriangle}
          accent="amber"
        />
        <AnalystStatCard
          label="Resolved Today"
          value={data.resolved_today_cases}
          icon={CheckCircle2}
          accent="emerald"
        />
        <AnalystStatCard
          label="Avg Open Age (hrs)"
          value={data.average_case_age_hours ?? "—"}
          icon={Clock}
          accent="slate"
        />
      </div>
    </div>
  );
}
