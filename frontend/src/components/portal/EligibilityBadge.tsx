import { CheckCircle2, XCircle } from "lucide-react";

export function EligibilityBadge({
  eligible,
  reason,
}: {
  eligible: boolean;
  reason?: string;
}) {
  return (
    <span
      title={reason}
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        eligible
          ? "border-emerald-200 bg-emerald-50 text-emerald-700"
          : "border-slate-200 bg-slate-100 text-slate-600"
      }`}
    >
      {eligible ? (
        <CheckCircle2 className="h-3.5 w-3.5" />
      ) : (
        <XCircle className="h-3.5 w-3.5" />
      )}
      {eligible ? "Eligible" : "Ineligible"}
    </span>
  );
}
