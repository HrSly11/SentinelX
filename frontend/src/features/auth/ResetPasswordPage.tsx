import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowLeft, KeyRound, Shield } from "lucide-react";
import { toast } from "sonner";
import { confirmPasswordReset } from "@/api/auth";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Input";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { passwordPolicySchema } from "@/lib/validation";

interface ResetFormValues {
  token: string;
  new_password: string;
  confirm_password: string;
}

export function ResetPasswordPage() {
  const { t } = useI18n();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const resetSchema = useMemo(
    () =>
      z
        .object({
          token: z.string().trim().min(6, t("reset.tokenInvalid")),
          new_password: passwordPolicySchema,
          confirm_password: z.string().min(1, t("reset.confirmRequired")),
        })
        .refine((vals) => vals.new_password === vals.confirm_password, {
          message: t("reset.mismatch"),
          path: ["confirm_password"],
        }),
    [t]
  );

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetFormValues>({
    resolver: zodResolver(resetSchema),
    defaultValues: {
      token: searchParams.get("token") ?? "",
      new_password: "",
      confirm_password: "",
    },
  });

  const onSubmit = async (values: ResetFormValues) => {
    setErrorMsg(null);
    try {
      await confirmPasswordReset({
        token: values.token,
        new_password: values.new_password,
      });
      toast.success(t("reset.successToast"));
      navigate("/login", { replace: true });
    } catch (err) {
      setErrorMsg(getErrorMessage(err, t("reset.errorFallback")));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl border border-cyan-500/40 bg-cyan-50 text-cyan-700 dark:bg-cyan-950/50 dark:text-cyan-400">
            <Shield className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-slate-100">
            {t("reset.title")}
          </h1>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">{t("reset.subtitle")}</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900/90">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            {errorMsg && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-200">
                {errorMsg}
              </div>
            )}

            <div className="space-y-1.5">
              <Label htmlFor="token">{t("reset.tokenLabel")}</Label>
              <Input
                id="token"
                placeholder={t("reset.tokenPlaceholder")}
                className="font-mono text-xs"
                {...register("token")}
              />
              {errors.token && (
                <p className="text-xs text-rose-600 dark:text-rose-400">{errors.token.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="new_password">{t("reset.newPasswordLabel")}</Label>
              <Input id="new_password" type="password" {...register("new_password")} />
              {errors.new_password && (
                <p className="text-xs text-rose-600 dark:text-rose-400">
                  {errors.new_password.message}
                </p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="confirm_password">{t("reset.confirmPasswordLabel")}</Label>
              <Input id="confirm_password" type="password" {...register("confirm_password")} />
              {errors.confirm_password && (
                <p className="text-xs text-rose-600 dark:text-rose-400">
                  {errors.confirm_password.message}
                </p>
              )}
            </div>

            <Button type="submit" className="w-full" isLoading={isSubmitting}>
              <KeyRound className="h-4 w-4" />
              {t("reset.submit")}
            </Button>

            <div className="pt-2 text-center">
              <Link
                to="/login"
                className="inline-flex items-center gap-1.5 text-xs text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                {t("forgot.backSignIn")}
              </Link>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
