import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileWarning,
  ShieldAlert,
} from "lucide-react";
import { AnalystStatCard } from "@/components/analyst/AnalystStatCard";
import type { OperationsDashboard } from "@/types/operations";

export function OperationsStatsGrid({ data }: { data: OperationsDashboard }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <AnalystStatCard label="Total Disputes" value={data.total_disputes} icon={FileWarning} />
      <AnalystStatCard label="Open Disputes" value={data.open_disputes} icon={Clock} />
      <AnalystStatCard
        label="Closed Disputes"
        value={data.closed_disputes}
        icon={CheckCircle2}
        accent="emerald"
      />
      <AnalystStatCard
        label="Pending Approvals"
        value={data.pending_approvals}
        icon={ShieldAlert}
        accent="amber"
      />
      <AnalystStatCard
        label="At-Risk Cases"
        value={data.at_risk_cases}
        icon={AlertTriangle}
        accent="amber"
      />
      <AnalystStatCard
        label="Breached Cases"
        value={data.breached_cases}
        icon={AlertTriangle}
        accent="amber"
      />
      <AnalystStatCard
        label="Avg Resolution (hrs)"
        value={data.average_resolution_hours ?? "—"}
        icon={Clock}
        accent="slate"
      />
    </div>
  );
}
