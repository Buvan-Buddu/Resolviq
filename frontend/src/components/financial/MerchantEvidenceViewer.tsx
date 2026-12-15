export function MerchantEvidenceViewer({
  evidenceRef,
}: {
  evidenceRef: string | null;
}) {
  if (!evidenceRef) {
    return <p className="text-xs text-slate-500">No merchant representment evidence attached.</p>;
  }

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
      <span className="font-semibold text-slate-700">Simulated Merchant Evidence Ref: </span>
      <span className="font-mono text-[#0B1F3A] break-all">{evidenceRef}</span>
    </div>
  );
}
