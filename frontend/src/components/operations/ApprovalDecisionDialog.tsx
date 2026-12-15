import { useState } from "react";
import type { ApprovalRequestItem } from "@/types/operations";

interface ApprovalDecisionDialogProps {
  open: boolean;
  mode: "approve" | "reject";
  item: ApprovalRequestItem | null;
  isSubmitting: boolean;
  onConfirm: (notes: string) => Promise<void>;
  onCancel: () => void;
}

export function ApprovalDecisionDialog({
  open,
  mode,
  item,
  isSubmitting,
  onConfirm,
  onCancel,
}: ApprovalDecisionDialogProps) {
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (!open || !item) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (notes.trim().length < 5) {
      setError("Decision notes must be at least 5 characters.");
      return;
    }
    setError(null);
    await onConfirm(notes.trim());
    setNotes("");
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="approval-decision-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4"
    >
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg space-y-4"
      >
        <h3 id="approval-decision-title" className="text-lg font-semibold text-[#0B1F3A]">
          {mode === "approve" ? "Approve Write-Off" : "Reject Write-Off"} ({item.approval_reference})
        </h3>
        <p className="text-sm text-slate-600">
          Amount: <strong>{item.currency} {Number(item.requested_amount).toFixed(2)}</strong>
        </p>

        <div>
          <label htmlFor="decision-notes" className="block text-sm font-medium text-slate-700 mb-1">
            Decision Justification *
          </label>
          <textarea
            id="decision-notes"
            rows={3}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Record supervisor review rationale..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          {error && <p className="mt-1 text-xs text-rose-600">{error}</p>}
        </div>

        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={isSubmitting}
            className={`rounded-lg px-4 py-2 text-sm font-medium text-white disabled:opacity-50 ${
              mode === "approve" ? "bg-emerald-700 hover:bg-emerald-800" : "bg-rose-700 hover:bg-rose-800"
            }`}
          >
            {isSubmitting ? "Submitting..." : mode === "approve" ? "Confirm Approve" : "Confirm Reject"}
          </button>
        </div>
      </form>
    </div>
  );
}
