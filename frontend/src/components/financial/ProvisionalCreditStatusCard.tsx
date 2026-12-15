import { FinancialOperationStatusBadge } from "@/components/financial/FinancialOperationStatusBadge";
import type { ProvisionalCredit } from "@/types/financial";

interface ProvisionalCreditStatusCardProps {
  credit: ProvisionalCredit;
  isAnalystView?: boolean;
  canReverse?: boolean;
  isSubmitting?: boolean;
  onProcess?: () => void;
  onReverse?: () => void;
}

export function ProvisionalCreditStatusCard({
  credit,
  isAnalystView = false,
  canReverse = false,
  isSubmitting = false,
  onProcess,
  onReverse,
}: ProvisionalCreditStatusCardProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="font-mono text-xs text-slate-500">{credit.reference_id}</p>
          <h3 className="text-base font-semibold text-[#0B1F3A]">Provisional Credit</h3>
        </div>
        <FinancialOperationStatusBadge status={credit.status} />
      </div>

      <dl className="grid grid-cols-2 gap-3 text-sm">
        <div>
          <dt className="text-xs uppercase text-slate-500">Amount</dt>
          <dd className="font-semibold text-[#0B1F3A]">
            {credit.currency} {Number(credit.amount).toFixed(2)}
          </dd>
        </div>
        <div>
          <dt className="text-xs uppercase text-slate-500">Requested</dt>
          <dd className="text-slate-700">{new Date(credit.requested_at).toLocaleDateString()}</dd>
        </div>
        {credit.posted_at && (
          <div>
            <dt className="text-xs uppercase text-slate-500">Posted Date</dt>
            <dd className="text-emerald-700 font-medium">
              {new Date(credit.posted_at).toLocaleString()}
            </dd>
          </div>
        )}
        {credit.reversed_at && (
          <div>
            <dt className="text-xs uppercase text-slate-500">Reversed Date</dt>
            <dd className="text-amber-800 font-medium">
              {new Date(credit.reversed_at).toLocaleString()}
            </dd>
          </div>
        )}
      </dl>

      {isAnalystView && credit.last_error && (
        <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg p-2.5">
          Last error: {credit.last_error}
        </p>
      )}

      {isAnalystView && (
        <div className="flex flex-wrap gap-2 pt-1">
          {(credit.status === "REQUESTED" || credit.status === "FAILED") && onProcess && (
            <button
              type="button"
              disabled={isSubmitting}
              onClick={onProcess}
              className="rounded-lg bg-[#0B1F3A] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
            >
              {isSubmitting ? "Processing..." : "Process Credit Posting"}
            </button>
          )}
          {credit.status === "POSTED" && canReverse && onReverse && (
            <button
              type="button"
              disabled={isSubmitting}
              onClick={onReverse}
              className="rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-1.5 text-xs font-medium text-amber-800 hover:bg-amber-100 disabled:opacity-50"
            >
              {isSubmitting ? "Reversing..." : "Reverse Credit"}
            </button>
          )}
        </div>
      )}
    </section>
  );
}
