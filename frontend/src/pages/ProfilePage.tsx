import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "react-router-dom";
import { z } from "zod";
import { KeyRound, UserCheck } from "lucide-react";
import { FormField } from "@/components/FormField";
import { useAuth } from "@/context/AuthContext";
import { apiClient, ApiError } from "@/services/api";

const profileSchema = z.object({
  full_name: z.string().min(2, "Full name must be at least 2 characters."),
});

const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, "Current password is required."),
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

export function ProfilePage() {
  const { user, refreshUser, logout } = useAuth();
  const navigate = useNavigate();
  const [profileMsg, setProfileMsg] = useState<string | null>(null);
  const [profileErr, setProfileErr] = useState<string | null>(null);
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwErr, setPwErr] = useState<string | null>(null);

  const profileForm = useForm<z.infer<typeof profileSchema>>({
    resolver: zodResolver(profileSchema),
    values: { full_name: user?.full_name ?? "" },
  });

  const passwordForm = useForm<z.infer<typeof changePasswordSchema>>({
    resolver: zodResolver(changePasswordSchema),
  });

  const onUpdateProfile = async (values: z.infer<typeof profileSchema>) => {
    setProfileMsg(null);
    setProfileErr(null);
    try {
      await apiClient.updateProfile(values.full_name);
      await refreshUser();
      setProfileMsg("Profile updated successfully.");
    } catch (err) {
      setProfileErr(err instanceof ApiError ? err.message : "Failed to update profile.");
    }
  };

  const onChangePassword = async (values: z.infer<typeof changePasswordSchema>) => {
    setPwMsg(null);
    setPwErr(null);
    try {
      const res = await apiClient.changePassword({
        current_password: values.current_password,
        new_password: values.new_password,
      });
      setPwMsg(res.message);
      passwordForm.reset();
      await logout();
      navigate("/login", { replace: true });
    } catch (err) {
      setPwErr(err instanceof ApiError ? err.message : "Failed to change password.");
    }
  };

  if (!user) return null;

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Account Profile & Security</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage your personal details and password credentials.
        </p>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <div className="flex items-center gap-2">
          <UserCheck className="h-5 w-5 text-blue-700" />
          <h2 className="text-base font-semibold text-slate-900">Profile Details</h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm bg-slate-50 p-4 rounded-lg border border-slate-200">
          <div>
            <span className="text-xs text-slate-500 uppercase">Email</span>
            <p className="font-medium text-slate-900">{user.email}</p>
          </div>
          <div>
            <span className="text-xs text-slate-500 uppercase">Assigned Roles</span>
            <p className="font-medium text-slate-900">{user.roles.join(", ")}</p>
          </div>
        </div>

        {profileMsg && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-sm text-emerald-800">
            {profileMsg}
          </div>
        )}
        {profileErr && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2 text-sm text-rose-700">
            {profileErr}
          </div>
        )}

        <form onSubmit={profileForm.handleSubmit(onUpdateProfile)} className="space-y-4 max-w-md" noValidate>
          <FormField
            id="profile-full-name"
            label="Full name"
            error={profileForm.formState.errors.full_name?.message}
            {...profileForm.register("full_name")}
          />
          <button
            type="submit"
            disabled={profileForm.formState.isSubmitting}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {profileForm.formState.isSubmitting ? "Saving..." : "Save Profile"}
          </button>
        </form>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <div className="flex items-center gap-2">
          <KeyRound className="h-5 w-5 text-blue-700" />
          <h2 className="text-base font-semibold text-slate-900">Change Password</h2>
        </div>

        {pwMsg && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-sm text-emerald-800">
            {pwMsg}
          </div>
        )}
        {pwErr && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2 text-sm text-rose-700">
            {pwErr}
          </div>
        )}

        <form onSubmit={passwordForm.handleSubmit(onChangePassword)} className="space-y-4 max-w-md" noValidate>
          <FormField
            id="current-password"
            label="Current password"
            type="password"
            autoComplete="current-password"
            error={passwordForm.formState.errors.current_password?.message}
            {...passwordForm.register("current_password")}
          />
          <FormField
            id="new-password"
            label="New password"
            type="password"
            autoComplete="new-password"
            error={passwordForm.formState.errors.new_password?.message}
            {...passwordForm.register("new_password")}
          />
          <FormField
            id="confirm-new-password"
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            error={passwordForm.formState.errors.confirm_password?.message}
            {...passwordForm.register("confirm_password")}
          />
          <button
            type="submit"
            disabled={passwordForm.formState.isSubmitting}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {passwordForm.formState.isSubmitting ? "Updating..." : "Update Password"}
          </button>
        </form>
      </section>
    </div>
  );
}
