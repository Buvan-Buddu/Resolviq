interface ChargebackSubmissionPanelProps {
  disputeStatus: string;
  isSubmitting: boolean;
  onSubmitChargeback: () => void;
}

export function ChargebackSubmissionPanel({
  disputeStatus,
  isSubmitting,
  onSubmitChargeback,
}: ChargebackSubmissionPanelProps) {
  const canSubmit = ["SUBMITTED", "UNDER_REVIEW", "CHARGEBACK_RAISED"].includes(disputeStatus);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <h3 className="text-base font-semibold text-[#0B1F3A]">Simulated Card Network</h3>
      <p className="text-xs text-slate-600">
        Submit this case to the simulated card network (MockCardNetworkAdapter).
      </p>
      <button
        type="button"
        disabled={!canSubmit || isSubmitting}
        onClick={onSubmitChargeback}
        className="rounded-lg bg-[#0B1F3A] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
      >
        {isSubmitting ? "Submitting..." : "Submit Chargeback"}
      </button>
    </section>
  );
}
