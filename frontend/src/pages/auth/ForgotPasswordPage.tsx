import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Link } from "react-router-dom";
import { z } from "zod";
import { Mail } from "lucide-react";
import { FormField } from "@/components/FormField";
import { apiClient, ApiError } from "@/services/api";

const forgotSchema = z.object({
  email: z.string().email("Please enter a valid email address."),
});

type ForgotFormValues = z.infer<typeof forgotSchema>;

export function ForgotPasswordPage() {
  const [submittedMessage, setSubmittedMessage] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotFormValues>({
    resolver: zodResolver(forgotSchema),
  });

  const onSubmit = async (values: ForgotFormValues) => {
    setServerError(null);
    try {
      const res = await apiClient.forgotPassword(values.email);
      setSubmittedMessage(res.message);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Request failed.");
    }
  };

  return (
    <div className="mx-auto max-w-md py-8">
      <div className="rounded-xl border border-slate-200 bg-white p-6 sm:p-8 shadow-xs">
        <div className="flex items-center gap-2.5 mb-6">
          <Mail className="h-6 w-6 text-blue-700" />
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Forgot Password</h1>
            <p className="text-xs text-slate-500">Request a single-use password reset token</p>
          </div>
        </div>

        {submittedMessage && (
          <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800">
            {submittedMessage}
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
            id="forgot-email"
            label="Email address"
            type="email"
            autoComplete="email"
            error={errors.email?.message}
            {...register("email")}
          />

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {isSubmitting ? "Sending..." : "Send Reset Instructions"}
          </button>
        </form>

        <div className="mt-6 flex items-center justify-between text-xs text-slate-600">
          <Link to="/login" className="font-medium text-blue-700 hover:text-blue-800">
            Back to Sign In
          </Link>
          <Link to="/reset-password" className="font-medium text-blue-700 hover:text-blue-800">
            Have a reset token?
          </Link>
        </div>
      </div>
    </div>
  );
}
