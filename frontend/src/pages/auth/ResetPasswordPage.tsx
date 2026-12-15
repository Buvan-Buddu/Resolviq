import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { KeyRound } from "lucide-react";
import { FormField } from "@/components/FormField";
import { apiClient, ApiError } from "@/services/api";

const resetSchema = z
  .object({
    token: z.string().min(16, "Please enter a valid reset token."),
    new_password: z
      .string()
      .min(12, "Password must be at least 12 characters.")
      .regex(/[A-Z]/, "Password must include an uppercase letter.")
      .regex(/[a-z]/, "Password must include a lowercase letter.")
      .regex(/\d/, "Password must include a digit.")
      .regex(/[^A-Za-z0-9]/, "Password must include a special character."),
    confirm_password: z.string(),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Passwords do not match.",
    path: ["confirm_password"],
  });

type ResetFormValues = z.infer<typeof resetSchema>;

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetFormValues>({
    resolver: zodResolver(resetSchema),
    defaultValues: {
      token: searchParams.get("token") ?? "",
    },
  });

  const onSubmit = async (values: ResetFormValues) => {
    setServerError(null);
    setSuccessMessage(null);
    try {
      const res = await apiClient.resetPassword(values.token, values.new_password);
      setSuccessMessage(res.message);
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Password reset failed.");
    }
  };

  return (
    <div className="mx-auto max-w-md py-8">
      <div className="rounded-xl border border-slate-200 bg-white p-6 sm:p-8 shadow-xs">
        <div className="flex items-center gap-2.5 mb-6">
          <KeyRound className="h-6 w-6 text-blue-700" />
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Reset Password</h1>
            <p className="text-xs text-slate-500">Enter your reset token and choose a new password</p>
          </div>
        </div>

        {successMessage && (
          <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800">
            {successMessage}{" "}
            <Link to="/login" className="font-semibold underline">
              Sign in now
            </Link>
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
            id="reset-token"
            label="Reset token"
            type="text"
            error={errors.token?.message}
            {...register("token")}
          />

          <FormField
            id="reset-new-password"
            label="New password"
            type="password"
            autoComplete="new-password"
            error={errors.new_password?.message}
            {...register("new_password")}
          />

          <FormField
            id="reset-confirm-password"
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            error={errors.confirm_password?.message}
            {...register("confirm_password")}
          />

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {isSubmitting ? "Resetting..." : "Reset Password"}
          </button>
        </form>
      </div>
    </div>
  );
}
