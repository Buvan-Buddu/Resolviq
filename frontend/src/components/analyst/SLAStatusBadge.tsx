import type { SLAStatusType } from "@/types/analyst";

const STYLES: Record<SLAStatusType, string> = {
  ON_TRACK: "border-emerald-200 bg-emerald-50 text-emerald-700",
  AT_RISK: "border-amber-200 bg-amber-50 text-amber-800",
  BREACHED: "border-rose-200 bg-rose-50 text-rose-700",
  NONE: "border-slate-200 bg-slate-100 text-slate-600",
};

const LABELS: Record<SLAStatusType, string> = {
  ON_TRACK: "On Track",
  AT_RISK: "At Risk",
  BREACHED: "Breached",
  NONE: "No SLA",
};

export function SLAStatusBadge({ status }: { status: SLAStatusType }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${STYLES[status]}`}
    >
      {LABELS[status]}
    </span>
  );
}
