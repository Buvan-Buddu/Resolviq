import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import type { RoleCode } from "@/types/auth";

interface RoleWorkspacePageProps {
  title: string;
  subtitle: string;
  role: RoleCode;
}

export function RoleWorkspacePage({ title, subtitle, role }: RoleWorkspacePageProps) {
  const { user } = useAuth();

  return (
    <div className="space-y-6">
      <div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 border border-blue-200 px-2.5 py-0.5 text-xs font-medium text-blue-700">
          <ShieldCheck className="h-3.5 w-3.5" />
          {role}
        </span>
        <h1 className="mt-2 text-2xl font-semibold text-slate-900">{title}</h1>
        <p className="mt-1 text-sm text-slate-600">{subtitle}</p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h2 className="text-sm font-semibold text-slate-900">Authenticated Session Summary</h2>
        <dl className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div>
            <dt className="text-xs text-slate-500 uppercase">Signed in as</dt>
            <dd className="font-medium text-slate-900">{user?.full_name}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500 uppercase">Email</dt>
            <dd className="font-medium text-slate-900">{user?.email}</dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-xs text-slate-500 uppercase">Active Permissions</dt>
            <dd className="mt-1 flex flex-wrap gap-1.5">
              {user?.permissions.map((perm) => (
                <span
                  key={perm}
                  className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-mono text-slate-700"
                >
                  {perm}
                </span>
              ))}
            </dd>
          </div>
        </dl>
      </div>
    </div>
  );
}
