import { FinancialOperationStatusBadge } from "@/components/financial/FinancialOperationStatusBadge";
import type { NetworkSubmission } from "@/types/financial";

export function NetworkSubmissionHistory({ submissions }: { submissions: NetworkSubmission[] }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <h3 className="text-base font-semibold text-[#0B1F3A]">Network Submission History</h3>
      {submissions.length === 0 ? (
        <p className="text-sm text-slate-500">No simulated network submissions recorded.</p>
      ) : (
        <ul className="divide-y divide-slate-100 text-sm">
          {submissions.map((s) => (
            <li key={s.id} className="py-2.5 flex items-center justify-between gap-2">
              <div>
                <p className="font-mono text-xs font-semibold text-[#0B1F3A]">
                  {s.network_reference} ({s.submission_type})
                </p>
                <p className="text-xs text-slate-500">
                  {new Date(s.submitted_at).toLocaleString()}
                </p>
              </div>
              <FinancialOperationStatusBadge status={s.submission_status} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
