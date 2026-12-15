import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { getDefaultRouteForRoles } from "@/types/auth";

export function AccessDeniedPage() {
  const { user } = useAuth();
  const homeRoute = user ? getDefaultRouteForRoles(user.roles) : "/login";

  return (
    <div className="flex flex-col items-center justify-center py-20 text-center">
      <ShieldAlert className="h-12 w-12 text-rose-600 mb-3" />
      <h1 className="text-2xl font-semibold text-slate-900">Access Denied</h1>
      <p className="mt-1.5 max-w-md text-sm text-slate-600">
        You do not have the required role or permissions to access this workspace.
      </p>
      <Link
        to={homeRoute}
        className="mt-6 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
      >
        Return to Workspace
      </Link>
    </div>
  );
}
