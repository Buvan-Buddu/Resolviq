import { useQuery } from "@tanstack/react-query";
import { Users } from "lucide-react";
import { EmptyState } from "@/components/portal/EmptyState";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";

export function TeamWorkloadPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["team-workload"],
    queryFn: apiClient.getTeamWorkload,
  });

  if (isLoading) return <LoadingState message="Loading team workload..." />;
  if (isError || !data) {
    return (
      <ErrorState
        message={error instanceof ApiError ? error.message : "Failed to load team workload."}
        onRetry={() => void refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#0B1F3A]">Team Workload</h1>
        <p className="mt-1 text-sm text-slate-600">
          Active case distribution and SLA breaches across dispute analysts.
        </p>
      </div>

      {data.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No active analysts"
          description="No active dispute analysts or supervisors found."
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-600">
              <tr>
                <th className="px-4 py-3">Analyst</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Roles</th>
                <th className="px-4 py-3">Active Cases</th>
                <th className="px-4 py-3">Breached Cases</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-3 font-medium text-[#0B1F3A]">{a.full_name}</td>
                  <td className="px-4 py-3 text-slate-600">{a.email}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{a.roles.join(", ")}</td>
                  <td className="px-4 py-3 font-semibold">{a.active_cases_count}</td>
                  <td className="px-4 py-3 font-semibold text-rose-700">
                    {a.breached_cases_count}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
