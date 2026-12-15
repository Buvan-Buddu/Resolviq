import { Link } from "react-router-dom";
import { CasePriorityIndicator } from "@/components/analyst/CasePriorityIndicator";
import { CaseStatusBadge } from "@/components/analyst/CaseStatusBadge";
import { SLACountdown } from "@/components/analyst/SLACountdown";
import { SLAStatusBadge } from "@/components/analyst/SLAStatusBadge";
import type { AnalystCaseQueueItem } from "@/types/analyst";

interface CaseQueueTableProps {
  cases: AnalystCaseQueueItem[];
  onAssignClick?: (item: AnalystCaseQueueItem) => void;
}

export function CaseQueueTable({ cases, onAssignClick }: CaseQueueTableProps) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-600">
          <tr>
            <th className="px-4 py-3">Case Ref</th>
            <th className="px-4 py-3">Merchant / Tx</th>
            <th className="px-4 py-3">Reason</th>
            <th className="px-4 py-3">Amount</th>
            <th className="px-4 py-3">Analyst</th>
            <th className="px-4 py-3">SLA</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3 text-right">Action</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {cases.map((c) => (
            <tr key={c.id} className="hover:bg-slate-50/70">
              <td className="px-4 py-3 font-mono font-semibold text-[#0B1F3A]">
                <div className="flex items-center gap-2">
                  <CasePriorityIndicator slaStatus={c.sla.sla_status} />
                  <Link to={`/analyst/cases/${c.id}`} className="hover:underline">
                    {c.case_reference}
                  </Link>
                </div>
              </td>
              <td className="px-4 py-3">
                <div className="font-medium text-slate-900">{c.merchant_name}</div>
                <div className="text-xs text-slate-500 font-mono">{c.external_tx_ref}</div>
              </td>
              <td className="px-4 py-3 text-slate-600">{c.reason_display_name}</td>
              <td className="px-4 py-3 font-medium">
                {c.currency} {Number(c.dispute_amount).toFixed(2)}
              </td>
              <td className="px-4 py-3 text-xs text-slate-700">
                {c.assigned_analyst_name ?? <span className="text-amber-700 font-medium">Unassigned</span>}
              </td>
              <td className="px-4 py-3 space-y-1">
                <div>
                  <SLAStatusBadge status={c.sla.sla_status} />
                </div>
                <SLACountdown sla={c.sla} />
              </td>
              <td className="px-4 py-3">
                <CaseStatusBadge status={c.status} />
              </td>
              <td className="px-4 py-3 text-right space-x-2">
                {onAssignClick && (
                  <button
                    type="button"
                    onClick={() => onAssignClick(c)}
                    className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    {c.assigned_analyst_id ? "Reassign" : "Assign"}
                  </button>
                )}
                <Link
                  to={`/analyst/cases/${c.id}/investigate`}
                  className="inline-flex rounded-lg bg-[#0B1F3A] px-2.5 py-1 text-xs font-medium text-white hover:bg-[#123A63]"
                >
                  Investigate
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
