import { Download, FileText } from "lucide-react";
import { env } from "@/config/env";
import { getAccessToken } from "@/services/api";
import type { AnalystEvidenceItem } from "@/types/analyst";

export function EvidenceViewer({
  caseId,
  evidences,
}: {
  caseId: string;
  evidences: AnalystEvidenceItem[];
}) {
  const handleDownload = async (ev: AnalystEvidenceItem) => {
    const token = getAccessToken();
    const res = await fetch(
      `${env.apiBaseUrl}/analyst/cases/${caseId}/evidence/${ev.id}/download`,
      {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        credentials: "include",
      },
    );
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = ev.file_name;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
      <div className="flex items-center gap-2">
        <FileText className="h-4 w-4 text-[#0B1F3A]" />
        <h2 className="text-base font-semibold text-[#0B1F3A]">Submitted Evidence</h2>
      </div>
      {evidences.length === 0 ? (
        <p className="text-sm text-slate-500">No evidence files attached.</p>
      ) : (
        <ul className="divide-y divide-slate-100 text-sm">
          {evidences.map((ev) => (
            <li key={ev.id} className="py-2.5 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-medium text-slate-900">{ev.file_name}</p>
                <p className="text-xs text-slate-500">
                  {ev.evidence_type ?? "SUPPORTING"} • {(ev.file_size_bytes / 1024).toFixed(1)} KB
                </p>
              </div>
              <button
                type="button"
                onClick={() => void handleDownload(ev)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                Download
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
