import type { AnalystCaseDetail } from "@/types/analyst";

export function TransactionSummary({ detail }: { detail: AnalystCaseDetail }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <h2 className="text-base font-semibold text-[#0B1F3A]">Transaction & Cardholder</h2>
      <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
        <div>
          <dt className="text-xs uppercase text-slate-500">Cardholder</dt>
          <dd className="font-medium text-slate-900">
            {detail.cardholder_name} ({detail.cardholder_customer_ref})
          </dd>
        </div>
        <div>
          <dt className="text-xs uppercase text-slate-500">Masked Card</dt>
          <dd className="font-mono text-slate-900">{detail.masked_pan}</dd>
        </div>
        <div>
          <dt className="text-xs uppercase text-slate-500">Merchant</dt>
          <dd className="font-medium text-slate-900">{detail.merchant_name}</dd>
        </div>
        <div>
          <dt className="text-xs uppercase text-slate-500">Transaction Amount</dt>
          <dd className="font-medium text-slate-900">
            {detail.transaction_currency} {Number(detail.transaction_amount).toFixed(2)}
          </dd>
        </div>
        <div>
          <dt className="text-xs uppercase text-slate-500">Tx Reference</dt>
          <dd className="font-mono text-xs text-slate-700">{detail.external_tx_ref}</dd>
        </div>
        <div>
          <dt className="text-xs uppercase text-slate-500">Posting Date</dt>
          <dd className="text-slate-700">{new Date(detail.posting_date).toLocaleDateString()}</dd>
        </div>
      </dl>
    </section>
  );
}
