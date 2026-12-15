import type { DisputeStatus } from "@/types/portal";

const STATUS_STYLES: Record<DisputeStatus, string> = {
  SUBMITTED: "border-blue-200 bg-blue-50 text-blue-700",
  UNDER_REVIEW: "border-indigo-200 bg-indigo-50 text-indigo-700",
  INFO_REQUESTED: "border-amber-200 bg-amber-50 text-amber-800",
  CHARGEBACK_RAISED: "border-purple-200 bg-purple-50 text-purple-700",
  MERCHANT_RESPONDED: "border-cyan-200 bg-cyan-50 text-cyan-800",
  PRE_ARBITRATION: "border-rose-200 bg-rose-50 text-rose-700",
  RESOLVED: "border-emerald-200 bg-emerald-50 text-emerald-700",
  CLOSED: "border-slate-200 bg-slate-100 text-slate-700",
};

export function DisputeStatusBadge({ status }: { status: DisputeStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[status]}`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}
