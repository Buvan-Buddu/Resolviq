import { FinancialOperationStatusBadge } from "@/components/financial/FinancialOperationStatusBadge";
import type { CreditEligibility } from "@/types/financial";

interface CreditEligibilityPanelProps {
  eligibility: CreditEligibility;
  isSubmitting: boolean;
  onRequestCredit?: () => void;
}

export function CreditEligibilityPanel({
  eligibility,
  isSubmitting,
  onRequestCredit,
}: CreditEligibilityPanelProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-base font-semibold text-[#0B1F3A]">Provisional Credit Eligibility</h3>
        <FinancialOperationStatusBadge status={eligibility.eligibility_status} />
      </div>

      <p className="text-sm text-slate-700">{eligibility.explanation}</p>

      <dl className="grid grid-cols-2 gap-3 text-xs bg-slate-50 p-3 rounded-lg border border-slate-200">
        <div>
          <dt className="text-slate-500 uppercase">Dispute Amount</dt>
          <dd className="font-semibold text-[#0B1F3A]">
            {eligibility.currency} {Number(eligibility.dispute_amount).toFixed(2)}
          </dd>
        </div>
        <div>
          <dt className="text-slate-500 uppercase">Configured Threshold</dt>
          <dd className="font-semibold text-slate-800">
            {eligibility.configured_threshold
              ? `${eligibility.currency} ${Number(eligibility.configured_threshold).toFixed(2)}`
              : "N/A"}
          </dd>
        </div>
      </dl>

      {eligibility.eligibility_status === "ELIGIBLE" && onRequestCredit && (
        <button
          type="button"
          disabled={isSubmitting}
          onClick={onRequestCredit}
          className="rounded-lg bg-[#0B1F3A] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
        >
          {isSubmitting ? "Requesting..." : "Request Provisional Credit"}
        </button>
      )}
    </section>
  );
}
