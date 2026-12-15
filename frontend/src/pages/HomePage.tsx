import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Database, Server, AlertTriangle, RefreshCw } from "lucide-react";
import { apiClient } from "@/services/api";

export function HomePage() {
  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ["health"],
    queryFn: apiClient.getHealth,
    retry: false,
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Platform Foundation
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            ResolvIQ Phase 0 environment shell and backend connectivity status.
          </p>
        </div>

        <button
          type="button"
          onClick={() => refetch()}
          disabled={isFetching}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 shadow-xs hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${isFetching ? "animate-spin" : ""}`} />
          Refresh Status
        </button>
      </div>

      {/* System Health Card */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2.5">
            <Server className="h-5 w-5 text-blue-700" />
            <h2 className="text-base font-semibold text-slate-900">API & Infrastructure Health</h2>
          </div>

          {!isLoading && !isError && data && (
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
                data.status === "ok"
                  ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                  : "bg-amber-50 text-amber-700 border border-amber-200"
              }`}
            >
              {data.status === "ok" ? (
                <CheckCircle2 className="h-3.5 w-3.5" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5" />
              )}
              {data.status === "ok" ? "Operational" : "Degraded"}
            </span>
          )}
        </div>

        {isLoading && (
          <p className="text-sm text-slate-500">Checking backend health endpoint...</p>
        )}

        {isError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            Backend API is currently unreachable. Start the FastAPI server on port 8000 to verify
            live connectivity.
          </div>
        )}

        {data && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <div className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                API Service
              </div>
              <div className="mt-1 text-sm font-semibold text-slate-900">
                {data.service} v{data.version}
              </div>
              <div className="mt-0.5 text-xs text-slate-500">{data.environment}</div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500 uppercase tracking-wider">
                <Database className="h-3.5 w-3.5" />
                PostgreSQL
              </div>
              <div className="mt-1 text-sm font-semibold text-slate-900 capitalize">
                {data.dependencies.database}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <div className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                Redis
              </div>
              <div className="mt-1 text-sm font-semibold text-slate-900 capitalize">
                {data.dependencies.redis}
              </div>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
