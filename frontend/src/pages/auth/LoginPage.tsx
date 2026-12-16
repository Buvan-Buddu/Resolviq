import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { ShieldCheck } from "lucide-react";
import { FormField } from "@/components/FormField";
import { useAuth } from "@/context/AuthContext";
import { ApiError } from "@/services/api";
import { getDefaultRouteForRoles } from "@/types/auth";

const loginSchema = z.object({
  email: z.string().email("Please enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

type LoginFormValues = z.infer<typeof loginSchema>;

function getSafeRedirectTarget(nextParam: string | null, fallback: string): string {
  if (!nextParam) return fallback;
  if (nextParam.startsWith("/") && !nextParam.startsWith("//")) {
    return nextParam;
  }
  return fallback;
}

export function LoginPage() {
  const { user, isAuthenticated, isInitializing, login, sessionExpired, clearSessionExpired } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  if (!isInitializing && isAuthenticated && user) {
    return <Navigate to={getDefaultRouteForRoles(user.roles)} replace />;
  }

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    clearSessionExpired();
    try {
      const user = await login(values);
      const fallback = getDefaultRouteForRoles(user.roles);
      const target = getSafeRedirectTarget(searchParams.get("next"), fallback);
      navigate(target, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        setServerError(err.message);
      } else {
        setServerError("Unable to sign in. Please try again.");
      }
    }
  };

  return (
    <div className="mx-auto max-w-md py-8">
      <div className="rounded-xl border border-slate-200 bg-white p-6 sm:p-8 shadow-xs">
        <div className="flex items-center gap-2.5 mb-6">
          <ShieldCheck className="h-6 w-6 text-blue-700" />
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Sign in to ResolvIQ</h1>
            <p className="text-xs text-slate-500">Banking Dispute Resolution Portal</p>
          </div>
        </div>

        {sessionExpired && (
          <div
            role="alert"
            className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-sm text-amber-800"
          >
            Your session expired. Please sign in again.
          </div>
        )}

        {serverError && (
          <div
            role="alert"
            className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700"
          >
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <FormField
            id="login-email"
            label="Email address"
            type="email"
            autoComplete="email"
            error={errors.email?.message}
            {...register("email")}
          />

          <FormField
            id="login-password"
            label="Password"
            type="password"
            autoComplete="current-password"
            error={errors.password?.message}
            {...register("password")}
          />

          <div className="flex items-center justify-end">
            <Link
              to="/forgot-password"
              className="text-xs font-medium text-blue-700 hover:text-blue-800"
            >
              Forgot password?
            </Link>
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {isSubmitting ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-slate-600">
          New cardholder?{" "}
          <Link to="/register" className="font-medium text-blue-700 hover:text-blue-800">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
