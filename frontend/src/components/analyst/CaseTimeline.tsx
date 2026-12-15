import { Clock } from "lucide-react";
import type { AnalystTimelineItem } from "@/types/analyst";

export function CaseTimeline({ timeline }: { timeline: AnalystTimelineItem[] }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
      <div className="flex items-center gap-2">
        <Clock className="h-4 w-4 text-[#0B1F3A]" />
        <h2 className="text-base font-semibold text-[#0B1F3A]">Case Timeline</h2>
      </div>

      {timeline.length === 0 ? (
        <p className="text-sm text-slate-500">No timeline events recorded.</p>
      ) : (
        <ol className="space-y-3 text-sm">
          {timeline.map((item) => (
            <li key={item.id} className="border-l-2 border-[#0B1F3A] pl-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-[#0B1F3A]">{item.action_type}</span>
                <span className="text-xs text-slate-400">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </div>
              <p className="text-slate-700">{item.description}</p>
              <p className="text-xs text-slate-500">
                Actor: {item.actor_name ?? "System"}
                {item.previous_status && item.new_status && item.previous_status !== item.new_status
                  ? ` • ${item.previous_status} → ${item.new_status}`
                  : ""}
              </p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
