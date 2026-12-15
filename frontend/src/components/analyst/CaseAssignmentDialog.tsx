import { useState } from "react";
import type { AnalystSummary } from "@/types/analyst";

interface CaseAssignmentDialogProps {
  open: boolean;
  caseReference: string;
  isReassign: boolean;
  analysts: AnalystSummary[];
  isSubmitting: boolean;
  onConfirm: (analystId: string, reason?: string) => Promise<void>;
  onCancel: () => void;
}

export function CaseAssignmentDialog({
  open,
  caseReference,
  isReassign,
  analysts,
  isSubmitting,
  onConfirm,
  onCancel,
}: CaseAssignmentDialogProps) {
  const [analystId, setAnalystId] = useState("");
  const [reason, setReason] = useState("");

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="assign-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg space-y-4">
        <h3 id="assign-dialog-title" className="text-lg font-semibold text-[#0B1F3A]">
          {isReassign ? "Reassign Case" : "Assign Case"} ({caseReference})
        </h3>

        <div>
          <label htmlFor="assign-analyst-select" className="block text-sm font-medium text-slate-700 mb-1">
            Select Analyst
          </label>
          <select
            id="assign-analyst-select"
            value={analystId}
            onChange={(e) => setAnalystId(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">Choose an analyst...</option>
            {analysts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.full_name} ({a.active_cases_count} active)
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="assign-reason" className="block text-sm font-medium text-slate-700 mb-1">
            Reason (optional)
          </label>
          <input
            id="assign-reason"
            type="text"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Workload balancing / specialization"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="flex justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={!analystId || isSubmitting}
            onClick={() => void onConfirm(analystId, reason || undefined)}
            className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
          >
            {isSubmitting ? "Saving..." : isReassign ? "Reassign" : "Assign"}
          </button>
        </div>
      </div>
    </div>
  );
}
