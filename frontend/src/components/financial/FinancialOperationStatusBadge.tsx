const STYLES: Record<string, string> = {
  ELIGIBLE: "border-emerald-200 bg-emerald-50 text-emerald-700",
  NOT_ELIGIBLE: "border-slate-200 bg-slate-100 text-slate-600",
  REQUESTED: "border-blue-200 bg-blue-50 text-blue-700",
  POSTED: "border-emerald-200 bg-emerald-50 text-emerald-700",
  REVERSED: "border-amber-200 bg-amber-50 text-amber-800",
  FAILED: "border-rose-200 bg-rose-50 text-rose-700",
  ACKNOWLEDGED: "border-emerald-200 bg-emerald-50 text-emerald-700",
  ACCEPTED: "border-emerald-200 bg-emerald-50 text-emerald-700",
  PENDING: "border-amber-200 bg-amber-50 text-amber-800",
  REJECTED: "border-rose-200 bg-rose-50 text-rose-700",
};

export function FinancialOperationStatusBadge({ status }: { status?: string | null }) {
  const safeStatus = status ?? "UNKNOWN";
  const cls = STYLES[safeStatus] ?? "border-slate-200 bg-slate-100 text-slate-700";
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      {safeStatus.replace(/_/g, " ")}
    </span>
  );
}
