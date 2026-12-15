import { CaseStatusBadge } from "@/components/analyst/CaseStatusBadge";
import { SLACountdown } from "@/components/analyst/SLACountdown";
import { SLAStatusBadge } from "@/components/analyst/SLAStatusBadge";
import type { AnalystCaseDetail } from "@/types/analyst";

export function CaseDetailsPanel({ detail }: { detail: AnalystCaseDetail }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="font-mono text-xs text-slate-500">{detail.case_reference}</p>
          <h2 className="text-lg font-semibold text-[#0B1F3A]">{detail.reason_display_name}</h2>
          <p className="text-xs text-slate-500">
            Created {new Date(detail.created_at).toLocaleString()}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <SLAStatusBadge status={detail.sla.sla_status} />
          <CaseStatusBadge status={detail.status} />
        </div>
      </div>

      <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4 border-t border-slate-100 pt-4 text-sm">
        <div>
          <dt className="text-xs uppercase text-slate-500">Dispute Amount</dt>
          <dd className="font-semibold text-[#0B1F3A]">
            {detail.currency} {Number(detail.dispute_amount).toFixed(2)}
          </dd>
        </div>
        <div>
          <dt className="text-xs uppercase text-slate-500">Assigned Analyst</dt>
          <dd className="font-medium text-slate-900">
            {detail.assigned_analyst_name ?? "Unassigned"}
          </dd>
        </div>
        <div>
          <dt className="text-xs uppercase text-slate-500">SLA Remaining</dt>
          <dd>
            <SLACountdown sla={detail.sla} />
          </dd>
        </div>
      </dl>

      <div>
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Cardholder Description
        </h3>
        <p className="mt-1 text-sm text-slate-800">{detail.description}</p>
      </div>
    </section>
  );
}
