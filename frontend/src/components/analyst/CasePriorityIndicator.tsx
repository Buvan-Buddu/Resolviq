import type { SLAStatusType } from "@/types/analyst";

export function CasePriorityIndicator({ slaStatus }: { slaStatus: SLAStatusType }) {
  const color =
    slaStatus === "BREACHED"
      ? "bg-rose-600"
      : slaStatus === "AT_RISK"
        ? "bg-amber-500"
        : slaStatus === "ON_TRACK"
          ? "bg-emerald-500"
          : "bg-slate-300";

  return (
    <span
      title={`Priority: ${slaStatus}`}
      className={`inline-block h-2.5 w-2.5 rounded-full ${color}`}
      aria-label={`SLA priority ${slaStatus}`}
    />
  );
}
