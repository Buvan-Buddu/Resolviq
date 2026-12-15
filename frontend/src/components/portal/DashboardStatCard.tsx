import type { LucideIcon } from "lucide-react";

interface DashboardStatCardProps {
  label: string;
  value: number | string;
  icon: LucideIcon;
  accent?: "navy" | "emerald" | "amber" | "slate";
}

export function DashboardStatCard({
  label,
  value,
  icon: Icon,
  accent = "navy",
}: DashboardStatCardProps) {
  const accentStyles = {
    navy: "bg-[#0B1F3A]/10 text-[#0B1F3A]",
    emerald: "bg-emerald-50 text-emerald-700",
    amber: "bg-amber-50 text-amber-700",
    slate: "bg-slate-100 text-slate-700",
  }[accent];

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
          {label}
        </span>
        <span className={`rounded-lg p-2 ${accentStyles}`}>
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <div className="mt-3 text-2xl font-semibold text-[#0B1F3A]">{value}</div>
    </div>
  );
}
