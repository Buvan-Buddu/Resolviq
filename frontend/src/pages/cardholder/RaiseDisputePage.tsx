import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { ConfirmationDialog } from "@/components/portal/ConfirmationDialog";
import { ErrorState } from "@/components/portal/ErrorState";
import { EvidenceUploader } from "@/components/portal/EvidenceUploader";
import { FormStepper } from "@/components/portal/FormStepper";
import { LoadingState } from "@/components/portal/LoadingState";
import { TransactionTable } from "@/components/portal/TransactionTable";
import { apiClient, ApiError } from "@/services/api";
import type {
  DisputeDetail,
  InitialEvidencePayload,
  ReasonCodeDetail,
  TransactionItem,
} from "@/types/portal";

const STEP_LABELS = [
  "Transaction",
  "Reason",
  "Questions",
  "Details & Evidence",
  "Review",
  "Submit",
  "Confirmation",
];

export function RaiseDisputePage() {
  const [searchParams] = useSearchParams();
  const preselectedTxId = searchParams.get("transaction_id");

  const [step, setStep] = useState(1);
  const [selectedTx, setSelectedTx] = useState<TransactionItem | null>(null);
  const [selectedReason, setSelectedReason] = useState<ReasonCodeDetail | null>(null);
  const [reasonDetails, setReasonDetails] = useState<Record<string, string>>({});
  const [disputeAmount, setDisputeAmount] = useState("");
  const [description, setDescription] = useState("");
  const [evidenceItems, setEvidenceItems] = useState<InitialEvidencePayload[]>([]);
  const [stepError, setStepError] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [submittedDispute, setSubmittedDispute] = useState<DisputeDetail | null>(null);

  const txQuery = useQuery({
    queryKey: ["transactions-for-dispute"],
    queryFn: () => apiClient.listTransactions({ page: 1, page_size: 50 }),
  });

  const reasonQuery = useQuery({
    queryKey: ["reason-codes"],
    queryFn: apiClient.listReasonCodes,
  });

  useEffect(() => {
    if (preselectedTxId && txQuery.data && !selectedTx) {
      const found = txQuery.data.items.find((t) => t.id === preselectedTxId && t.eligible);
      if (found) {
        setSelectedTx(found);
        setDisputeAmount(String(found.amount));
        setStep(2);
      }
    }
  }, [preselectedTxId, txQuery.data, selectedTx]);

  const submitMutation = useMutation({
    mutationFn: apiClient.submitDispute,
    onSuccess: (data) => {
      setConfirmOpen(false);
      setSubmittedDispute(data);
      setStep(7);
    },
    onError: (err) => {
      setConfirmOpen(false);
      setStep(5);
      setStepError(err instanceof ApiError ? err.message : "Failed to submit dispute.");
    },
  });

  const validateStep3 = (): boolean => {
    if (!selectedReason) return false;
    if (selectedReason.code === "GOODS_NOT_RECEIVED") {
      if (!reasonDetails.expected_delivery_date) {
        setStepError("Expected delivery date is required for Goods Not Received.");
        return false;
      }
      if (!reasonDetails.merchant_contact_date) {
        setStepError("Merchant contact date is required for Goods Not Received.");
        return false;
      }
    } else if (selectedReason.code === "INCORRECT_AMOUNT") {
      if (!reasonDetails.agreed_amount) {
        setStepError("Agreed transaction amount is required.");
        return false;
      }
    } else if (selectedReason.code === "CANCELLED_RECURRING") {
      if (!reasonDetails.cancellation_date) {
        setStepError("Subscription cancellation date is required.");
        return false;
      }
    }
    return true;
  };

  const validateStep4 = (): boolean => {
    if (!selectedTx || !selectedReason) return false;
    const amt = Number(disputeAmount);
    if (!disputeAmount || Number.isNaN(amt) || amt <= 0) {
      setStepError("Dispute amount must be greater than zero.");
      return false;
    }
    if (amt > Number(selectedTx.amount)) {
      setStepError("Dispute amount cannot exceed the transaction amount.");
      return false;
    }
    if (description.trim().length < 10) {
      setStepError("Please provide at least 10 characters describing the dispute.");
      return false;
    }
    const missingRequired = selectedReason.evidence_requirements
      .filter((req) => req.required)
      .filter(
        (req) => !evidenceItems.some((item) => item.evidence_type === req.type),
      );
    if (missingRequired.length > 0) {
      setStepError(
        `Missing required evidence: ${missingRequired.map((r) => r.label).join(", ")}.`,
      );
      return false;
    }
    return true;
  };

  const handleConfirmSubmit = () => {
    if (!selectedTx || !selectedReason || submitMutation.isPending) return;
    setStepError(null);
    setStep(6);
    submitMutation.mutate({
      transaction_id: selectedTx.id,
      reason_code_id: selectedReason.id,
      dispute_amount: Number(disputeAmount).toFixed(2),
      description: description.trim(),
      reason_details: reasonDetails,
      initial_evidence: evidenceItems,
    });
  };

  if (txQuery.isLoading || reasonQuery.isLoading) {
    return <LoadingState message="Loading dispute submission wizard..." />;
  }
  if (txQuery.isError || reasonQuery.isError) {
    return <ErrorState message="Unable to load transactions or reason codes." />;
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-semibold text-[#0B1F3A]">Raise a Dispute</h1>
        <p className="mt-1 text-sm text-slate-600">
          Complete the guided steps below to submit your dispute case.
        </p>
      </div>

      <FormStepper steps={STEP_LABELS} currentStep={step} />

      {stepError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3.5 text-sm text-rose-800">
          {stepError}
        </div>
      )}

      {step === 1 && (
        <div className="space-y-4">
          <h2 className="text-base font-semibold text-[#0B1F3A]">
            Step 1: Select an Eligible Transaction
          </h2>
          <TransactionTable
            transactions={txQuery.data?.items ?? []}
            onSelectForDispute={(tx) => {
              setStepError(null);
              setSelectedTx(tx);
              setDisputeAmount(String(tx.amount));
              setStep(2);
            }}
          />
        </div>
      )}

      {step === 2 && selectedTx && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <h2 className="text-base font-semibold text-[#0B1F3A]">
            Step 2: Select Dispute Reason
          </h2>
          <p className="text-xs text-slate-500">
            Disputing <strong>{selectedTx.merchant_name}</strong> ({selectedTx.currency}{" "}
            {Number(selectedTx.amount).toFixed(2)})
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {(reasonQuery.data ?? []).map((rc) => {
              const active = selectedReason?.id === rc.id;
              return (
                <button
                  key={rc.id}
                  type="button"
                  onClick={() => {
                    setStepError(null);
                    setSelectedReason(rc);
                  }}
                  className={`rounded-xl border p-4 text-left transition-colors ${
                    active
                      ? "border-[#0B1F3A] bg-[#0B1F3A]/5 ring-1 ring-[#0B1F3A]"
                      : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <div className="font-semibold text-sm text-[#0B1F3A]">{rc.display_name}</div>
                  <div className="mt-1 text-xs text-slate-600">{rc.description}</div>
                  <div className="mt-2 text-[11px] text-slate-500">
                    SLA: {rc.default_sla_days} days • Provisional credit:{" "}
                    {rc.provisional_credit_eligible ? "Eligible" : "Requires review"}
                  </div>
                </button>
              );
            })}
          </div>

          <div className="flex justify-between pt-2">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
            >
              Back
            </button>
            <button
              type="button"
              onClick={() => {
                if (!selectedReason) {
                  setStepError("Please select a dispute reason.");
                  return;
                }
                setStepError(null);
                setStep(3);
              }}
              className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63]"
            >
              Continue
            </button>
          </div>
        </div>
      )}

      {step === 3 && selectedReason && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <h2 className="text-base font-semibold text-[#0B1F3A]">
            Step 3: Reason-Specific Questions ({selectedReason.display_name})
          </h2>

          {selectedReason.code === "GOODS_NOT_RECEIVED" && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="expected-delivery" className="block text-sm font-medium text-slate-700 mb-1">
                  Expected Delivery Date *
                </label>
                <input
                  id="expected-delivery"
                  type="date"
                  value={reasonDetails.expected_delivery_date ?? ""}
                  onChange={(e) =>
                    setReasonDetails((d) => ({ ...d, expected_delivery_date: e.target.value }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="merchant-contact-date" className="block text-sm font-medium text-slate-700 mb-1">
                  Date You Contacted Merchant *
                </label>
                <input
                  id="merchant-contact-date"
                  type="date"
                  value={reasonDetails.merchant_contact_date ?? ""}
                  onChange={(e) =>
                    setReasonDetails((d) => ({ ...d, merchant_contact_date: e.target.value }))
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
          )}

          {selectedReason.code === "INCORRECT_AMOUNT" && (
            <div className="max-w-xs">
              <label htmlFor="agreed-amount" className="block text-sm font-medium text-slate-700 mb-1">
                Agreed Receipt Amount *
              </label>
              <input
                id="agreed-amount"
                type="number"
                step="0.01"
                value={reasonDetails.agreed_amount ?? ""}
                onChange={(e) =>
                  setReasonDetails((d) => ({ ...d, agreed_amount: e.target.value }))
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          {selectedReason.code === "CANCELLED_RECURRING" && (
            <div className="max-w-xs">
              <label htmlFor="cancellation-date" className="block text-sm font-medium text-slate-700 mb-1">
                Subscription Cancellation Date *
              </label>
              <input
                id="cancellation-date"
                type="date"
                value={reasonDetails.cancellation_date ?? ""}
                onChange={(e) =>
                  setReasonDetails((d) => ({ ...d, cancellation_date: e.target.value }))
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          {!["GOODS_NOT_RECEIVED", "INCORRECT_AMOUNT", "CANCELLED_RECURRING"].includes(
            selectedReason.code,
          ) && (
            <div>
              <label htmlFor="additional-context" className="block text-sm font-medium text-slate-700 mb-1">
                Additional Context (optional)
              </label>
              <input
                id="additional-context"
                type="text"
                placeholder="e.g., Card was in my possession / item arrived damaged"
                value={reasonDetails.additional_context ?? ""}
                onChange={(e) =>
                  setReasonDetails((d) => ({ ...d, additional_context: e.target.value }))
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}

          <div className="flex justify-between pt-2">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
            >
              Back
            </button>
            <button
              type="button"
              onClick={() => {
                if (validateStep3()) {
                  setStepError(null);
                  setStep(4);
                }
              }}
              className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63]"
            >
              Continue
            </button>
          </div>
        </div>
      )}

      {step === 4 && selectedTx && selectedReason && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
          <h2 className="text-base font-semibold text-[#0B1F3A]">
            Step 4: Dispute Details & Required Evidence
          </h2>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="dispute-amount" className="block text-sm font-medium text-slate-700 mb-1">
                Dispute Amount ({selectedTx.currency}) *
              </label>
              <input
                id="dispute-amount"
                type="number"
                step="0.01"
                value={disputeAmount}
                onChange={(e) => setDisputeAmount(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label htmlFor="dispute-description" className="block text-sm font-medium text-slate-700 mb-1">
              Dispute Description *
            </label>
            <textarea
              id="dispute-description"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Explain what happened with this transaction..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <EvidenceUploader
            requirements={selectedReason.evidence_requirements}
            items={evidenceItems}
            onAdd={(item) => {
              setStepError(null);
              setEvidenceItems((prev) => [...prev, item]);
            }}
            onRemove={(idx) =>
              setEvidenceItems((prev) => prev.filter((_, i) => i !== idx))
            }
            onError={(msg) => setStepError(msg)}
          />

          <div className="flex justify-between pt-2">
            <button
              type="button"
              onClick={() => setStep(3)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
            >
              Back
            </button>
            <button
              type="button"
              onClick={() => {
                if (validateStep4()) {
                  setStepError(null);
                  setStep(5);
                }
              }}
              className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63]"
            >
              Review Submission
            </button>
          </div>
        </div>
      )}

      {step === 5 && selectedTx && selectedReason && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
          <h2 className="text-base font-semibold text-[#0B1F3A]">
            Step 5: Review Dispute Details
          </h2>

          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm bg-slate-50 p-4 rounded-lg border border-slate-200">
            <div>
              <dt className="text-xs uppercase text-slate-500">Merchant</dt>
              <dd className="font-medium text-slate-900">{selectedTx.merchant_name}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase text-slate-500">Dispute Amount</dt>
              <dd className="font-medium text-slate-900">
                {selectedTx.currency} {Number(disputeAmount).toFixed(2)}
              </dd>
            </div>
            <div>
              <dt className="text-xs uppercase text-slate-500">Reason</dt>
              <dd className="font-medium text-slate-900">{selectedReason.display_name}</dd>
            </div>
            <div>
              <dt className="text-xs uppercase text-slate-500">Attached Evidence</dt>
              <dd className="font-medium text-slate-900">{evidenceItems.length} file(s)</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs uppercase text-slate-500">Description</dt>
              <dd className="mt-1 text-slate-800">{description}</dd>
            </div>
          </dl>

          <div className="flex justify-between pt-2">
            <button
              type="button"
              onClick={() => setStep(4)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
            >
              Edit Details
            </button>
            <button
              type="button"
              onClick={() => setConfirmOpen(true)}
              className="rounded-lg bg-[#0B1F3A] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#123A63]"
            >
              Submit Dispute
            </button>
          </div>
        </div>
      )}

      {step === 6 && (
        <LoadingState message="Submitting your dispute and securing evidence..." />
      )}

      {step === 7 && submittedDispute && (
        <div className="rounded-xl border border-emerald-200 bg-white p-8 text-center shadow-xs space-y-4">
          <CheckCircle2 className="mx-auto h-12 w-12 text-emerald-600" />
          <h2 className="text-xl font-semibold text-[#0B1F3A]">
            Dispute Submitted Successfully
          </h2>
          <p className="text-sm text-slate-600">
            Your unique case reference number is:
          </p>
          <div className="inline-block rounded-lg bg-slate-100 px-4 py-2 font-mono text-lg font-bold text-[#0B1F3A]">
            {submittedDispute.case_reference}
          </div>
          <div className="pt-4 flex justify-center gap-3">
            <Link
              to={`/cardholder/disputes/${submittedDispute.id}`}
              className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63]"
            >
              View Case Details
            </Link>
            <Link
              to="/cardholder/disputes"
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              My Disputes
            </Link>
          </div>
        </div>
      )}

      <ConfirmationDialog
        open={confirmOpen}
        title="Confirm Dispute Submission"
        description="Once submitted, your dispute case will be logged for investigation and cannot be duplicated for this transaction."
        isSubmitting={submitMutation.isPending}
        onConfirm={handleConfirmSubmit}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}
