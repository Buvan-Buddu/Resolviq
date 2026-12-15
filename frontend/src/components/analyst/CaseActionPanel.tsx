import { useState } from "react";
import type {
  CaseTransitionAction,
  ResolutionOutcome,
} from "@/types/analyst";
import type { DisputeStatus } from "@/types/portal";

interface CaseActionPanelProps {
  status: DisputeStatus;
  isSubmitting: boolean;
  onTransition: (
    action: CaseTransitionAction,
    outcome?: ResolutionOutcome,
    notes?: string,
  ) => Promise<void>;
  onOpenRequestInfo: () => void;
}

export function CaseActionPanel({
  status,
  isSubmitting,
  onTransition,
  onOpenRequestInfo,
}: CaseActionPanelProps) {
  const [outcome, setOutcome] = useState<ResolutionOutcome>("CARDHOLDER_WON");

  if (status === "CLOSED") {
    return (
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">
        This case is <strong>CLOSED</strong> and cannot be modified.
      </div>
    );
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <h2 className="text-base font-semibold text-[#0B1F3A]">Case Actions</h2>
      <div className="flex flex-wrap items-center gap-2.5">
        {status === "SUBMITTED" && (
          <button
            type="button"
            disabled={isSubmitting}
            onClick={() => void onTransition("START_INVESTIGATION")}
            className="rounded-lg bg-[#0B1F3A] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
          >
            Start Investigation
          </button>
        )}

        {status === "INFO_REQUESTED" && (
          <button
            type="button"
            disabled={isSubmitting}
            onClick={() => void onTransition("RESUME_INVESTIGATION")}
            className="rounded-lg bg-[#0B1F3A] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
          >
            Resume Investigation
          </button>
        )}

        {(status === "SUBMITTED" || status === "UNDER_REVIEW") && (
          <button
            type="button"
            disabled={isSubmitting}
            onClick={onOpenRequestInfo}
            className="rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-800 hover:bg-amber-100 disabled:opacity-50"
          >
            Request Information
          </button>
        )}

        {status === "UNDER_REVIEW" && (
          <button
            type="button"
            disabled={isSubmitting}
            onClick={() => void onTransition("PREPARE_CHARGEBACK")}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            Prepare Chargeback
          </button>
        )}

        {["UNDER_REVIEW", "CHARGEBACK_RAISED", "MERCHANT_RESPONDED", "PRE_ARBITRATION"].includes(
          status,
        ) && (
          <div className="flex items-center gap-2">
            <select
              aria-label="Resolution outcome"
              value={outcome}
              onChange={(e) => setOutcome(e.target.value as ResolutionOutcome)}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
            >
              <option value="CARDHOLDER_WON">Cardholder Won</option>
              <option value="MERCHANT_WON">Merchant Won</option>
              <option value="WRITTEN_OFF">Written Off</option>
            </select>
            <button
              type="button"
              disabled={isSubmitting}
              onClick={() => void onTransition("RECORD_OUTCOME", outcome)}
              className="rounded-lg bg-emerald-700 px-3.5 py-2 text-xs font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              Record Outcome
            </button>
          </div>
        )}

        {status === "RESOLVED" && (
          <button
            type="button"
            disabled={isSubmitting}
            onClick={() => void onTransition("CLOSE_CASE")}
            className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            Close Case
          </button>
        )}
      </div>
    </section>
  );
}
