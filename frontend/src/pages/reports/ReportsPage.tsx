import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileSpreadsheet } from "lucide-react";
import { apiClient } from "@/services/api";

export function ReportsPage() {
  const [selectedType, setSelectedType] = useState("DISPUTE_SUMMARY");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const { data: reportTypes } = useQuery({
    queryKey: ["reports", "types"],
    queryFn: () => apiClient.getReportTypes(),
  });

  const filterParams = {
    start_date: startDate ? `${startDate}T00:00:00Z` : undefined,
    end_date: endDate ? `${endDate}T23:59:59Z` : undefined,
    status: statusFilter || undefined,
  };

  const { data: preview, isLoading, isError } = useQuery({
    queryKey: ["reports", "preview", selectedType, filterParams],
    queryFn: () => apiClient.previewReport(selectedType, filterParams),
  });

  const handleExportCsv = async () => {
    setExportError(null);
    setExporting(true);
    try {
      const blob = await apiClient.exportReportCsv(selectedType, filterParams);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${selectedType.toLowerCase()}_report.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "CSV export failed");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#0B1F3A]">Operational Reports & CSV Exports</h1>
          <p className="text-sm text-slate-600">
            Preview filtered operational reports and export sanitized CSV files with audit logging.
          </p>
        </div>

        <button
          type="button"
          onClick={handleExportCsv}
          disabled={exporting}
          className="inline-flex items-center gap-2 rounded-lg bg-[#0B1F3A] px-4 py-2 text-sm font-medium text-white hover:bg-[#123A63] disabled:opacity-50"
        >
          <Download className="h-4 w-4" />
          {exporting ? "Exporting CSV..." : "Export CSV"}
        </button>
      </div>

      {exportError && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {exportError}
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Report Type</label>
          <select
            aria-label="Report Type"
            value={selectedType}
            onChange={(e) => setSelectedType(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {(reportTypes ?? [{ type: "DISPUTE_SUMMARY", title: "Dispute Summary Report" }]).map(
              (rt) => (
                <option key={rt.type} value={rt.type}>
                  {rt.title}
                </option>
              ),
            )}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Start Date</label>
          <input
            type="date"
            aria-label="Report Start Date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">End Date</label>
          <input
            type="date"
            aria-label="Report End Date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Status / Action Filter</label>
          <input
            type="text"
            aria-label="Status Filter"
            placeholder="e.g. SUBMITTED, APPROVED"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-[#0B1F3A]" />
            <h2 className="text-sm font-semibold text-[#0B1F3A]">
              {preview?.title ?? "Report Preview"}
            </h2>
          </div>
          <span className="text-xs text-slate-500">Total rows: {preview?.total ?? 0}</span>
        </div>

        {isLoading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading report preview...</div>
        ) : isError ? (
          <div className="p-8 text-center text-sm text-red-600">Failed to load report preview.</div>
        ) : !preview || preview.rows.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No matching rows found for this report and filter selection.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-xs">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  {preview.columns.map((col) => (
                    <th key={col} className="px-4 py-2.5 text-left font-semibold text-slate-700">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {preview.rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-slate-50/70">
                    {preview.columns.map((col) => (
                      <td key={col} className="px-4 py-2 text-slate-700 whitespace-nowrap">
                        {String(row[col] ?? "")}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
