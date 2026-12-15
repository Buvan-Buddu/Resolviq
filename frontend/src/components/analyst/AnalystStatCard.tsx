import type { LucideIcon } from "lucide-react";
import { DashboardStatCard } from "@/components/portal/DashboardStatCard";

export function AnalystStatCard({
  label,
  value,
  icon,
  accent = "navy",
}: {
  label: string;
  value: number | string;
  icon: LucideIcon;
  accent?: "navy" | "emerald" | "amber" | "slate";
}) {
  return <DashboardStatCard label={label} value={value} icon={icon} accent={accent} />;
}
