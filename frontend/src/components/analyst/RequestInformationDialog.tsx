import { useState } from "react";

interface RequestInformationDialogProps {
  open: boolean;
  isSubmitting: boolean;
  onConfirm: (items: string[], message: string) => Promise<void>;
  onCancel: () => void;
}

export function RequestInformationDialog({
  open,
  isSubmitting,
  onConfirm,
  onCancel,
}: RequestInformationDialogProps) {
  const [itemsText, setItemsText] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const items = itemsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (items.length === 0) {
      setError("Specify at least one requested item.");
      return;
    }
    if (message.trim().length < 5) {
      setError("Please provide a clear request message.");
      return;
    }
    setError(null);
    await onConfirm(items, message.trim());
    setItemsText("");
    setMessage("");
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="req-info-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4"
    >
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-lg space-y-4"
      >
        <h3 id="req-info-title" className="text-lg font-semibold text-[#0B1F3A]">
          Request Cardholder Information
        </h3>

        <div>
          <label htmlFor="req-items" className="block text-sm font-medium text-slate-700 mb-1">
            Missing Information Items (comma-separated)
          </label>
          <input
            id="req-items"
            type="text"
            value={itemsText}
            onChange={(e) => setItemsText(e.target.value)}
            placeholder="Signed affidavit, Merchant cancellation email"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label htmlFor="req-message" className="block text-sm font-medium text-slate-700 mb-1">
            Message to Cardholder
          </label>
          <textarea
            id="req-message"
            rows={3}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Please upload or clarify the requested details..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        {error && <p className="text-xs text-rose-600">{error}</p>}

        <div className="flex justify-end gap-3 pt-2">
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
            className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
          >
            {isSubmitting ? "Sending..." : "Send Request"}
          </button>
        </div>
      </form>
    </div>
  );
}
