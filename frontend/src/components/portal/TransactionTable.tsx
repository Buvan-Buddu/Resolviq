import { Link } from "react-router-dom";
import { EligibilityBadge } from "@/components/portal/EligibilityBadge";
import type { TransactionItem } from "@/types/portal";

interface TransactionTableProps {
  transactions: TransactionItem[];
  onSelectForDispute?: (tx: TransactionItem) => void;
}

export function TransactionTable({
  transactions,
  onSelectForDispute,
}: TransactionTableProps) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-600">
          <tr>
            <th className="px-4 py-3">Merchant</th>
            <th className="px-4 py-3">Card</th>
            <th className="px-4 py-3">Posted Date</th>
            <th className="px-4 py-3">Amount</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Eligibility</th>
            <th className="px-4 py-3 text-right">Action</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {transactions.map((tx) => (
            <tr key={tx.id} className="hover:bg-slate-50/70">
              <td className="px-4 py-3 font-medium text-[#0B1F3A]">
                <Link
                  to={`/cardholder/transactions/${tx.id}`}
                  className="hover:underline"
                >
                  {tx.merchant_name}
                </Link>
              </td>
              <td className="px-4 py-3 font-mono text-xs text-slate-600">
                •••• {tx.card_last_four}
              </td>
              <td className="px-4 py-3 text-slate-600">
                {new Date(tx.posting_date).toLocaleDateString()}
              </td>
              <td className="px-4 py-3 font-medium text-slate-900">
                {tx.currency} {Number(tx.amount).toFixed(2)}
              </td>
              <td className="px-4 py-3 text-xs font-medium text-slate-600">{tx.status}</td>
              <td className="px-4 py-3">
                <EligibilityBadge eligible={tx.eligible} reason={tx.eligibility_reason} />
              </td>
              <td className="px-4 py-3 text-right">
                {onSelectForDispute ? (
                  <button
                    type="button"
                    disabled={!tx.eligible}
                    onClick={() => onSelectForDispute(tx)}
                    className="rounded-lg bg-[#0B1F3A] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#123A63] disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
                  >
                    Select
                  </button>
                ) : (
                  <Link
                    to={`/cardholder/transactions/${tx.id}`}
                    className="text-xs font-medium text-[#123A63] hover:underline"
                  >
                    Details
                  </Link>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
