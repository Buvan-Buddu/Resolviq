import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { CaseActionPanel } from "@/components/analyst/CaseActionPanel";
import { CaseDetailsPanel } from "@/components/analyst/CaseDetailsPanel";
import { CaseTimeline } from "@/components/analyst/CaseTimeline";
import { EvidenceViewer } from "@/components/analyst/EvidenceViewer";
import { InternalNotesPanel } from "@/components/analyst/InternalNotesPanel";
import { RequestInformationDialog } from "@/components/analyst/RequestInformationDialog";
import { TransactionSummary } from "@/components/analyst/TransactionSummary";
import { ChargebackSubmissionPanel } from "@/components/financial/ChargebackSubmissionPanel";
import { CreditEligibilityPanel } from "@/components/financial/CreditEligibilityPanel";
import { CreditHistoryTimeline } from "@/components/financial/CreditHistoryTimeline";
import { MerchantResponsePanel } from "@/components/financial/MerchantResponsePanel";
import { NetworkSubmissionHistory } from "@/components/financial/NetworkSubmissionHistory";
import { PreArbitrationPanel } from "@/components/financial/PreArbitrationPanel";
import { ProvisionalCreditStatusCard } from "@/components/financial/ProvisionalCreditStatusCard";
import { ErrorState } from "@/components/portal/ErrorState";
import { LoadingState } from "@/components/portal/LoadingState";
import { useAuth } from "@/context/AuthContext";
import { apiClient, ApiError } from "@/services/api";
import type { CaseTransitionAction, ResolutionOutcome } from "@/types/analyst";

export function CaseInvestigationPage() {
  const { caseId = "" } = useParams();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [reqInfoOpen, setReqInfoOpen] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["analyst-case", caseId],
    queryFn: () => apiClient.getAnalystCaseDetail(caseId),
    enabled: Boolean(caseId),
  });

  const invalidateCase = () => {
    void queryClient.invalidateQueries({ queryKey: ["analyst-case", caseId] });
    void queryClient.invalidateQueries({ queryKey: ["analyst-cases"] });
    void queryClient.invalidateQueries({ queryKey: ["analyst-dashboard"] });
    void queryClient.invalidateQueries({ queryKey: ["credit-elig", caseId] });
    void queryClient.invalidateQueries({ queryKey: ["dispute-credit", caseId] });
    void queryClient.invalidateQueries({ queryKey: ["network-subs", caseId] });
    void queryClient.invalidateQueries({ queryKey: ["merchant-resps", caseId] });
  };

  const creditEligQuery = useQuery({
    queryKey: ["credit-elig", caseId],
    queryFn: () => apiClient.getCreditEligibility(caseId),
    enabled: Boolean(caseId),
  });

  const creditQuery = useQuery({
    queryKey: ["dispute-credit", caseId],
    queryFn: () => apiClient.getDisputeCredit(caseId),
    enabled: Boolean(caseId),
  });

  const creditHistQuery = useQuery({
    queryKey: ["credit-hist", creditQuery.data?.id],
    queryFn: () => apiClient.getCreditHistory(creditQuery.data!.id),
    enabled: Boolean(creditQuery.data?.id),
  });

  const networkSubsQuery = useQuery({
    queryKey: ["network-subs", caseId],
    queryFn: () => apiClient.listNetworkSubmissions(caseId),
    enabled: Boolean(caseId),
  });

  const merchantRespsQuery = useQuery({
    queryKey: ["merchant-resps", caseId],
    queryFn: () => apiClient.listMerchantResponses(caseId),
    enabled: Boolean(caseId),
  });

  const reqCreditMut = useMutation({
    mutationFn: () => apiClient.requestProvisionalCredit(caseId),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Credit request failed."),
  });

  const procCreditMut = useMutation({
    mutationFn: (creditId: string) => apiClient.processProvisionalCredit(creditId),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Credit processing failed."),
  });

  const revCreditMut = useMutation({
    mutationFn: (creditId: string) => apiClient.reverseProvisionalCredit(creditId),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Credit reversal failed."),
  });

  const submitCbMut = useMutation({
    mutationFn: () => apiClient.submitChargeback(caseId),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Chargeback submission failed."),
  });

  const simMrMut = useMutation({
    mutationFn: (scenario: string) => apiClient.simulateMerchantResponse(caseId, scenario),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Simulation failed."),
  });

  const revMrMut = useMutation({
    mutationFn: ({ id, decision, notes }: { id: string; decision: string; notes: string }) =>
      apiClient.reviewMerchantResponse(id, decision, notes),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Review failed."),
  });

  const preArbMut = useMutation({
    mutationFn: (justification: string) => apiClient.submitPreArbitration(caseId, justification),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Pre-arbitration failed."),
  });

  const assignSelfMutation = useMutation({
    mutationFn: () => apiClient.assignCase(caseId, user!.id, "Self-assigned for investigation"),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Assignment failed."),
  });

  const noteMutation = useMutation({
    mutationFn: (content: string) => apiClient.addInternalNote(caseId, content),
    onSuccess: invalidateCase,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Failed to save note."),
  });

  const transitionMutation = useMutation({
    mutationFn: ({
      action,
      outcome,
      notes,
    }: {
      action: CaseTransitionAction;
      outcome?: ResolutionOutcome;
      notes?: string;
    }) => apiClient.transitionCase(caseId, action, outcome, notes),
    onSuccess: () => {
      setActionError(null);
      invalidateCase();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Transition failed."),
  });

  const reqInfoMutation = useMutation({
    mutationFn: ({ items, message }: { items: string[]; message: string }) =>
      apiClient.requestAdditionalInfo(caseId, items, message),
    onSuccess: () => {
      setReqInfoOpen(false);
      setActionError(null);
      invalidateCase();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : "Request failed."),
  });

  if (isLoading) return <LoadingState message="Loading investigation workspace..." />;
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

        {!data.assigned_analyst_id && user && (
          <button
            type="button"
            disabled={assignSelfMutation.isPending}
            onClick={() => assignSelfMutation.mutate()}
            className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
          >
            {assignSelfMutation.isPending ? "Assigning..." : "Claim Case"}
          </button>
        )}
      </div>

      {actionError && <ErrorState message={actionError} />}

      <CaseDetailsPanel detail={data} />

      <CaseActionPanel
        status={data.status}
        isSubmitting={transitionMutation.isPending}
        onTransition={async (action, outcome, notes) => {
          await transitionMutation.mutateAsync({ action, outcome, notes });
        }}
        onOpenRequestInfo={() => setReqInfoOpen(true)}
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <TransactionSummary detail={data} />
        <EvidenceViewer caseId={data.id} evidences={data.evidences} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <InternalNotesPanel
          notes={data.internal_notes}
          isClosed={data.status === "CLOSED"}
          isSubmitting={noteMutation.isPending}
          onAddNote={async (content) => {
            await noteMutation.mutateAsync(content);
          }}
        />
        <CaseTimeline timeline={data.timeline} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {creditEligQuery.data?.eligibility_status && (
          <CreditEligibilityPanel
            eligibility={creditEligQuery.data}
            isSubmitting={reqCreditMut.isPending}
            onRequestCredit={() => reqCreditMut.mutate()}
          />
        )}
        {creditQuery.data?.id && (
          <ProvisionalCreditStatusCard
            credit={creditQuery.data}
            isAnalystView
            canReverse={data.resolution_outcome === "MERCHANT_WON"}
            isSubmitting={procCreditMut.isPending || revCreditMut.isPending}
            onProcess={() => procCreditMut.mutate(creditQuery.data!.id)}
            onReverse={() => revCreditMut.mutate(creditQuery.data!.id)}
          />
        )}
      </div>

      {creditHistQuery.data && (
        <CreditHistoryTimeline entries={creditHistQuery.data.ledger_entries} />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChargebackSubmissionPanel
          disputeStatus={data.status}
          isSubmitting={submitCbMut.isPending}
          onSubmitChargeback={() => submitCbMut.mutate()}
        />
        <NetworkSubmissionHistory
          submissions={Array.isArray(networkSubsQuery.data) ? networkSubsQuery.data : []}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <MerchantResponsePanel
          responses={Array.isArray(merchantRespsQuery.data) ? merchantRespsQuery.data : []}
          canSimulate={data.status === "CHARGEBACK_RAISED"}
          isSubmitting={simMrMut.isPending || revMrMut.isPending}
          onSimulateResponse={(scenario) => simMrMut.mutate(scenario)}
          onReviewResponse={(id, decision, notes) => revMrMut.mutate({ id, decision, notes })}
        />
        <PreArbitrationPanel
          disputeStatus={data.status}
          isSubmitting={preArbMut.isPending}
          onSubmitPreArbitration={(justification) => preArbMut.mutate(justification)}
        />
      </div>

      <RequestInformationDialog
        open={reqInfoOpen}
        isSubmitting={reqInfoMutation.isPending}
        onCancel={() => setReqInfoOpen(false)}
        onConfirm={async (items, message) => {
          await reqInfoMutation.mutateAsync({ items, message });
        }}
      />
    </div>
  );
}
