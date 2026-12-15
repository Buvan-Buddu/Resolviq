import { useState } from "react";

interface PreArbitrationPanelProps {
  disputeStatus: string;
  isSubmitting: boolean;
  onSubmitPreArbitration: (justification: string) => void;
}

export function PreArbitrationPanel({
  disputeStatus,
  isSubmitting,
  onSubmitPreArbitration,
}: PreArbitrationPanelProps) {
  const [justification, setJustification] = useState("");
  const eligible = disputeStatus === "MERCHANT_RESPONDED";

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <h3 className="text-base font-semibold text-[#0B1F3A]">Pre-Arbitration Preparation</h3>
      {!eligible ? (
        <p className="text-xs text-slate-500">
          Pre-arbitration is available after a merchant representment response is received.
        </p>
      ) : (
        <div className="space-y-3">
          <textarea
            rows={2}
            value={justification}
            onChange={(e) => setJustification(e.target.value)}
            placeholder="Provide analyst justification challenging merchant representment..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="button"
            disabled={isSubmitting || justification.trim().length < 10}
            onClick={() => onSubmitPreArbitration(justification.trim())}
            className="rounded-lg bg-[#0B1F3A] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
          >
            {isSubmitting ? "Submitting..." : "Submit Pre-Arbitration"}
          </button>
        </div>
      )}
    </section>
  );
}
