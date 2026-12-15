import type { SLAMetadata } from "@/types/analyst";

function formatRemaining(seconds: number): string {
  const abs = Math.abs(seconds);
  const days = Math.floor(abs / 86400);
  const hours = Math.floor((abs % 86400) / 3600);
  if (days > 0) return `${days}d ${hours}h`;
  const mins = Math.floor((abs % 3600) / 60);
  return `${hours}h ${mins}m`;
}

export function SLACountdown({ sla }: { sla: SLAMetadata }) {
  if (sla.remaining_seconds === null) {
    return <span className="text-xs text-slate-400">—</span>;
  }

  if (sla.is_overdue || sla.remaining_seconds <= 0) {
    return (
      <span className="text-xs font-semibold text-rose-700">
        Overdue by {formatRemaining(sla.remaining_seconds)}
      </span>
    );
  }

  return (
    <span
      className={`text-xs font-medium ${
        sla.sla_status === "AT_RISK" ? "text-amber-700 font-semibold" : "text-slate-700"
      }`}
    >
      {formatRemaining(sla.remaining_seconds)} left
    </span>
  );
}
