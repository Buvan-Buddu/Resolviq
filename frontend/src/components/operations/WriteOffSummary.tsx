export function WriteOffSummary({
  writeOffTotal,
  provisionalCreditTotal,
}: {
  writeOffTotal: string;
  provisionalCreditTotal: string;
}) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
          Total Write-Offs Processed
        </p>
        <p className="mt-2 text-2xl font-semibold text-[#0B1F3A]">
          USD {Number(writeOffTotal).toFixed(2)}
        </p>
      </div>
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
          Posted Provisional Credits
        </p>
        <p className="mt-2 text-2xl font-semibold text-[#123A63]">
          USD {Number(provisionalCreditTotal).toFixed(2)}
        </p>
      </div>
    </div>
  );
}
