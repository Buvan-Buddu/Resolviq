import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, ShieldAlert, Users } from "lucide-react";
import { AnalystStatCard } from "@/components/analyst/AnalystStatCard";
import { CaseAssignmentDialog } from "@/components/analyst/CaseAssignmentDialog";
import { CaseQueueTable } from "@/components/analyst/CaseQueueTable";
import { AnalystWorkloadCard } from "@/components/operations/AnalystWorkloadCard";
import { ApprovalDecisionDialog } from "@/components/operations/ApprovalDecisionDialog";
import { ApprovalRequestCard } from "@/components/operations/ApprovalRequestCard";
import { SLAEscalationIndicator } from "@/components/operations/SLAEscalationIndicator";
import { TeamPerformanceChart } from "@/components/operations/TeamPerformanceChart";
import { EmptyState } from "@/components/portal/EmptyState";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { apiClient, ApiError } from "@/services/api";
import type { AnalystCaseQueueItem } from "@/types/analyst";
import type { ApprovalRequestItem } from "@/types/operations";

export function SupervisorDashboardPage() {
  const queryClient = useQueryClient();
  const [decisionState, setDecisionState] = useState<{
    mode: "approve" | "reject";
    item: ApprovalRequestItem;
  } | null>(null);
  const [reassignTarget, setReassignTarget] = useState<AnalystCaseQueueItem | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const overviewQuery = useQuery({
    queryKey: ["supervisor-overview"],
    queryFn: apiClient.getSupervisorOverview,
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["supervisor-overview"] });
    void queryClient.invalidateQueries({ queryKey: ["analyst-cases"] });
  };

  const decisionMut = useMutation({
    mutationFn: ({
      id,
      mode,
      notes,
    }: {
      id: string;
      mode: "approve" | "reject";
      notes: string;
    }) =>
      mode === "approve"
        ? apiClient.approveRequest(id, notes)
        : apiClient.rejectRequest(id, notes),
    onSuccess: () => {
      setDecisionState(null);
      setActionError(null);
      invalidate();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Decision failed."),
  });

  const processWriteOffMut = useMutation({
    mutationFn: (id: string) => apiClient.processApprovedWriteOff(id),
    onSuccess: () => {
      setActionError(null);
      invalidate();
    },
    onError: (err) =>
      setActionError(err instanceof ApiError ? err.message : "Write-off processing failed."),
  });

  const reassignMut = useMutation({
    mutationFn: ({
      caseId,
      analystId,
      reason,
    }: {
      caseId: string;
      analystId: string;
      reason?: string;
    }) => apiClient.reassignCase(caseId, analystId, reason),
    onSuccess: () => {
      setReassignTarget(null);
      setActionError(null);
      invalidate();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Reassignment failed."),
  });

  if (overviewQuery.isLoading) return <LoadingState message="Loading supervisor workspace..." />;
  if (overviewQuery.isError || !overviewQuery.data) {
    return (
      <ErrorState
        message={
          overviewQuery.error instanceof ApiError
            ? overviewQuery.error.message
            : "Failed to load supervisor overview."
        }
        onRetry={() => void overviewQuery.refetch()}
      />
    );
  }

  const ov = overviewQuery.data;
  const workloadChartData = ov.team_workload.map((w) => ({
    label: w.full_name,
    count: w.active_cases_count,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#0B1F3A]">Supervisor Workspace</h1>
        <p className="mt-1 text-sm text-slate-600">
          Review high-value write-off approvals, SLA violations, and analyst team workloads.
        </p>
      </div>

      {actionError && <ErrorState message={actionError} />}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <AnalystStatCard
          label="Pending Approvals"
          value={ov.pending_approvals_count}
          icon={ShieldAlert}
          accent="amber"
        />
        <AnalystStatCard
          label="At-Risk Disputes"
          value={ov.at_risk_count}
          icon={AlertTriangle}
          accent="amber"
        />
        <AnalystStatCard
          label="Breached Disputes"
          value={ov.breached_count}
          icon={AlertTriangle}
          accent="amber"
        />
        <AnalystStatCard
          label="Resolved / Closed"
          value={`${ov.performance.total_resolved} / ${ov.performance.total_closed}`}
          icon={CheckCircle2}
          accent="emerald"
        />
      </div>

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-[#0B1F3A]">Pending Approval Requests</h2>
        {ov.pending_approvals.length === 0 ? (
          <EmptyState
            icon={ShieldAlert}
            title="No pending approvals"
            description="All write-off approval requests have been reviewed."
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {ov.pending_approvals.map((item) => (
              <ApprovalRequestCard
                key={item.id}
                item={item}
                onApprove={(it) => setDecisionState({ mode: "approve", item: it })}
                onReject={(it) => setDecisionState({ mode: "reject", item: it })}
              />
            ))}
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="space-y-3">
          <h2 className="text-base font-semibold text-[#0B1F3A]">Analyst Workload</h2>
          {ov.team_workload.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No active analysts"
              description="No active analysts found."
            />
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {ov.team_workload.map((a) => (
                <AnalystWorkloadCard key={a.id} analyst={a} />
              ))}
            </div>
          )}
        </section>

        <TeamPerformanceChart title="Active Cases by Analyst" data={workloadChartData} />
      </div>

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-[#0B1F3A]">
          Breached & At-Risk Disputes
        </h2>
        {[...ov.breached_cases, ...ov.at_risk_cases].length === 0 ? (
          <EmptyState
            icon={CheckCircle2}
            title="No SLA violations"
            description="No open disputes are currently breached or at risk."
          />
        ) : (
          <CaseQueueTable
            cases={[...ov.breached_cases, ...ov.at_risk_cases]}
            onAssignClick={(item) => setReassignTarget(item)}
          />
        )}
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
          <h2 className="text-base font-semibold text-[#0B1F3A]">SLA Escalation History</h2>
          {ov.escalations.length === 0 ? (
            <p className="text-sm text-slate-500">No SLA escalations recorded.</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {ov.escalations.map((ev) => (
                <li key={ev.id} className="py-2.5 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-mono text-xs font-semibold text-[#0B1F3A]">
                      {ev.case_reference} — {ev.merchant_name}
                    </p>
                    <p className="text-xs text-slate-500">{ev.notes}</p>
                  </div>
                  <SLAEscalationIndicator eventType={ev.event_type} />
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="space-y-3">
          <h2 className="text-base font-semibold text-[#0B1F3A]">Approval History</h2>
          {ov.approval_history.length === 0 ? (
            <p className="text-sm text-slate-500">No completed approval decisions yet.</p>
          ) : (
            <div className="space-y-3">
              {ov.approval_history.map((item) => (
                <ApprovalRequestCard
                  key={item.id}
                  item={item}
                  onProcessWriteOff={(it) => processWriteOffMut.mutate(it.id)}
                />
              ))}
            </div>
          )}
        </section>
      </div>

      <ApprovalDecisionDialog
        open={decisionState !== null}
        mode={decisionState?.mode ?? "approve"}
        item={decisionState?.item ?? null}
        isSubmitting={decisionMut.isPending}
        onCancel={() => setDecisionState(null)}
        onConfirm={async (notes) => {
          if (!decisionState) return;
          await decisionMut.mutateAsync({
            id: decisionState.item.id,
            mode: decisionState.mode,
            notes,
          });
        }}
      />

      <CaseAssignmentDialog
        open={reassignTarget !== null}
        caseReference={reassignTarget?.case_reference ?? ""}
        isReassign
        analysts={ov.team_workload}
        isSubmitting={reassignMut.isPending}
        onCancel={() => setReassignTarget(null)}
        onConfirm={async (analystId, reason) => {
          if (!reassignTarget) return;
          await reassignMut.mutateAsync({
            caseId: reassignTarget.id,
            analystId,
            reason,
          });
        }}
      />
    </div>
  );
}
