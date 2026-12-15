import type { CreditLedgerEntry } from "@/types/financial";

export function FinancialLedgerTable({ entries }: { entries: CreditLedgerEntry[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-600">
          <tr>
            <th className="px-4 py-3">Ledger Ref</th>
            <th className="px-4 py-3">Type</th>
            <th className="px-4 py-3">Direction</th>
            <th className="px-4 py-3">Amount</th>
            <th className="px-4 py-3">CMS Ref</th>
            <th className="px-4 py-3">Created</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {entries.map((e) => (
            <tr key={e.id}>
              <td className="px-4 py-3 font-mono text-xs font-semibold text-[#0B1F3A]">
                {e.reference_id}
              </td>
              <td className="px-4 py-3 text-slate-800">{e.transaction_type}</td>
              <td className="px-4 py-3 text-xs font-medium">{e.direction}</td>
              <td className="px-4 py-3 font-medium">
                {e.currency} {Number(e.amount).toFixed(2)}
              </td>
              <td className="px-4 py-3 font-mono text-xs text-slate-600">
                {e.processing_reference ?? "—"}
              </td>
              <td className="px-4 py-3 text-xs text-slate-500">
                {new Date(e.created_at).toLocaleString()}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
