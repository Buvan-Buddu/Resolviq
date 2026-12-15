import type { CreditLedgerEntry } from "@/types/financial";

export function CreditHistoryTimeline({ entries }: { entries: CreditLedgerEntry[] }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <h3 className="text-base font-semibold text-[#0B1F3A]">Credit & Ledger History</h3>
      {entries.length === 0 ? (
        <p className="text-sm text-slate-500">No ledger postings recorded yet.</p>
      ) : (
        <ol className="space-y-2.5 text-sm">
          {entries.map((entry) => (
            <li key={entry.id} className="border-l-2 border-[#0B1F3A] pl-3">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[#0B1F3A]">
                  {entry.transaction_type.replace(/_/g, " ")} ({entry.direction})
                </span>
                <span className="font-mono text-xs text-slate-600">{entry.reference_id}</span>
              </div>
              <p className="text-slate-700">
                {entry.currency} {Number(entry.amount).toFixed(2)}
              </p>
              <p className="text-xs text-slate-400">
                {new Date(entry.created_at).toLocaleString()}
              </p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
