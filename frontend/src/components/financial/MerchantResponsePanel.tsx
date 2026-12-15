import { useState } from "react";
import { MerchantEvidenceViewer } from "@/components/financial/MerchantEvidenceViewer";
import type { MerchantResponse } from "@/types/financial";

interface MerchantResponsePanelProps {
  responses: MerchantResponse[];
  canSimulate: boolean;
  isSubmitting: boolean;
  onSimulateResponse: (scenario: string) => void;
  onReviewResponse: (responseId: string, decision: string, notes: string) => void;
}

export function MerchantResponsePanel({
  responses,
  canSimulate,
  isSubmitting,
  onSimulateResponse,
  onReviewResponse,
}: MerchantResponsePanelProps) {
  const [scenario, setScenario] = useState("MERCHANT_REPRESENTS");
  const [notes, setNotes] = useState("");
  const [decision, setDecision] = useState("CHALLENGE_PRE_ARB");

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
      <h3 className="text-base font-semibold text-[#0B1F3A]">Merchant Responses</h3>

      {canSimulate && responses.length === 0 && (
        <div className="flex flex-wrap items-center gap-2 bg-slate-50 p-3 rounded-lg border border-slate-200">
          <select
            aria-label="Simulated merchant scenario"
            value={scenario}
            onChange={(e) => setScenario(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
          >
            <option value="MERCHANT_REPRESENTS">Merchant Represents</option>
            <option value="MERCHANT_ACCEPTS">Merchant Accepts Liability</option>
            <option value="NO_RESPONSE">No Merchant Response</option>
          </select>
          <button
            type="button"
            disabled={isSubmitting}
            onClick={() => onSimulateResponse(scenario)}
            className="rounded-lg bg-[#123A63] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#0B1F3A] disabled:opacity-50"
          >
            Simulate Merchant Response
          </button>
        </div>
      )}

      {responses.length === 0 ? (
        <p className="text-sm text-slate-500">No merchant responses received yet.</p>
      ) : (
        <ul className="space-y-3">
          {responses.map((mr) => (
            <li key={mr.id} className="rounded-lg border border-slate-200 p-4 space-y-2 text-sm">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#0B1F3A]">{mr.response_type}</span>
                <span className="text-xs text-slate-400">
                  {new Date(mr.received_at).toLocaleString()}
                </span>
              </div>
              <p className="text-slate-700">{mr.description}</p>
              <MerchantEvidenceViewer evidenceRef={mr.merchant_evidence_ref} />

              {mr.review_decision ? (
                <div className="text-xs text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-md p-2">
                  Reviewed: <strong>{mr.review_decision}</strong> — {mr.review_notes}
                </div>
              ) : (
                <div className="pt-2 space-y-2">
                  <div className="flex flex-wrap gap-2">
                    <select
                      aria-label="Review decision"
                      value={decision}
                      onChange={(e) => setDecision(e.target.value)}
                      className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs bg-white"
                    >
                      <option value="CHALLENGE_PRE_ARB">Challenge via Pre-Arbitration</option>
                      <option value="ACCEPT_MERCHANT">Accept Merchant Representment</option>
                      <option value="PARTIAL_SETTLE">Partial Settlement</option>
                    </select>
                    <input
                      type="text"
                      placeholder="Review justification..."
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
                    />
                    <button
                      type="button"
                      disabled={isSubmitting || notes.trim().length < 5}
                      onClick={() => onReviewResponse(mr.id, decision, notes.trim())}
                      className="rounded-lg bg-[#0B1F3A] px-3 py-1 text-xs font-medium text-white disabled:opacity-50"
                    >
                      Record Review
                    </button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
