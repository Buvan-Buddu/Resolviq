import type { AnalystSummary } from "@/types/analyst";

export function AnalystWorkloadCard({ analyst }: { analyst: AnalystSummary }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs space-y-2">
      <div className="flex items-center justify-between">
        <div>
          <p className="font-semibold text-sm text-[#0B1F3A]">{analyst.full_name}</p>
          <p className="text-xs text-slate-500">{analyst.email}</p>
        </div>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
          {analyst.active_cases_count} active
        </span>
      </div>
      <p className="text-xs text-rose-700 font-medium">
        Breached cases: {analyst.breached_cases_count}
      </p>
    </div>
  );
}
