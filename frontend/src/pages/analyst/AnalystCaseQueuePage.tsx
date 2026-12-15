import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Inbox } from "lucide-react";
import { CaseAssignmentDialog } from "@/components/analyst/CaseAssignmentDialog";
import { CaseQueueTable } from "@/components/analyst/CaseQueueTable";
import { EmptyState } from "@/components/portal/EmptyState";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { useAuth } from "@/context/AuthContext";
import { apiClient, ApiError } from "@/services/api";
import type { AnalystCaseQueueItem } from "@/types/analyst";

export function AnalystCaseQueuePage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isSupervisor = Boolean(
    user?.roles.includes("DISPUTE_SUPERVISOR") || user?.roles.includes("ADMINISTRATOR"),
  );

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [slaFilter, setSlaFilter] = useState("");
  const [assignmentFilter, setAssignmentFilter] = useState("");
  const [sortBy, setSortBy] = useState("sla_remaining");
  const [page, setPage] = useState(1);
  const [assignTarget, setAssignTarget] = useState<AnalystCaseQueueItem | null>(null);

  const queueQuery = useQuery({
    queryKey: ["analyst-cases", search, statusFilter, slaFilter, assignmentFilter, sortBy, page],
    queryFn: () =>
      apiClient.listAnalystCases({
        search: search || undefined,
        status: statusFilter || undefined,
        sla_status: slaFilter || undefined,
        assignment: assignmentFilter || undefined,
        sort_by: sortBy,
        page,
        page_size: 15,
      }),
  });

  const workloadQuery = useQuery({
    queryKey: ["team-workload"],
    queryFn: apiClient.getTeamWorkload,
    enabled: isSupervisor,
  });

  const assignMutation = useMutation({
    mutationFn: async ({
      caseId,
      analystId,
      reason,
      isReassign,
    }: {
      caseId: string;
      analystId: string;
      reason?: string;
      isReassign: boolean;
    }) =>
      isReassign
        ? apiClient.reassignCase(caseId, analystId, reason)
        : apiClient.assignCase(caseId, analystId, reason),
    onSuccess: () => {
      setAssignTarget(null);
      void queryClient.invalidateQueries({ queryKey: ["analyst-cases"] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#0B1F3A]">Analyst Case Queue</h1>
        <p className="mt-1 text-sm text-slate-600">
          Prioritized by least SLA time remaining (server-side UTC calculation).
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <input
          aria-label="Search cases"
          type="text"
          placeholder="Case ref, merchant, tx..."
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
        />

        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
        >
          <option value="">All Open Statuses</option>
          <option value="SUBMITTED">Submitted</option>
          <option value="UNDER_REVIEW">Under Review</option>
          <option value="INFO_REQUESTED">Info Requested</option>
          <option value="CHARGEBACK_RAISED">Chargeback Raised</option>
          <option value="RESOLVED">Resolved</option>
          <option value="CLOSED">Closed</option>
        </select>

        <select
          aria-label="Filter by SLA status"
          value={slaFilter}
          onChange={(e) => {
            setSlaFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
        >
          <option value="">All SLA States</option>
          <option value="BREACHED">Breached</option>
          <option value="AT_RISK">At Risk</option>
          <option value="ON_TRACK">On Track</option>
        </select>

        <select
          aria-label="Filter by assignment"
          value={assignmentFilter}
          onChange={(e) => {
            setAssignmentFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
        >
          <option value="">All Assignments</option>
          <option value="mine">Assigned to Me</option>
          <option value="unassigned">Unassigned</option>
          <option value="assigned">All Assigned</option>
        </select>

        <select
          aria-label="Sort cases"
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
        >
          <option value="sla_remaining">Least SLA Remaining</option>
          <option value="oldest">Oldest Case</option>
          <option value="amount">Dispute Amount</option>
        </select>
      </div>

      {queueQuery.isLoading ? (
        <LoadingState message="Loading case queue..." />
      ) : queueQuery.isError || !queueQuery.data ? (
        <ErrorState
          message={
            queueQuery.error instanceof ApiError
              ? queueQuery.error.message
              : "Failed to load case queue."
          }
          onRetry={() => void queueQuery.refetch()}
        />
      ) : queueQuery.data.items.length === 0 ? (
        <EmptyState
          icon={Inbox}
          title="No cases match your filters"
          description="Try clearing search or filter selections."
        />
      ) : (
        <>
          <CaseQueueTable
            cases={queueQuery.data.items}
            onAssignClick={isSupervisor ? (item) => setAssignTarget(item) : undefined}
          />
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>
              Page {queueQuery.data.page} of {queueQuery.data.total_pages} ({queueQuery.data.total} cases)
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= queueQuery.data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}

      <CaseAssignmentDialog
        open={assignTarget !== null}
        caseReference={assignTarget?.case_reference ?? ""}
        isReassign={Boolean(assignTarget?.assigned_analyst_id)}
        analysts={workloadQuery.data ?? []}
        isSubmitting={assignMutation.isPending}
        onCancel={() => setAssignTarget(null)}
        onConfirm={async (analystId, reason) => {
          if (!assignTarget) return;
          await assignMutation.mutateAsync({
            caseId: assignTarget.id,
            analystId,
            reason,
            isReassign: Boolean(assignTarget.assigned_analyst_id),
          });
        }}
      />
    </div>
  );
}
