import { AlertTriangle } from "lucide-react";

export function SLAEscalationIndicator({ eventType }: { eventType: string }) {
  const isBreach = eventType === "BREACHED";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        isBreach
          ? "border-rose-200 bg-rose-50 text-rose-700"
          : "border-amber-200 bg-amber-50 text-amber-800"
      }`}
    >
      <AlertTriangle className="h-3 w-3" />
      {isBreach ? "SLA Breached" : "At Risk Warning"}
    </span>
  );
}
