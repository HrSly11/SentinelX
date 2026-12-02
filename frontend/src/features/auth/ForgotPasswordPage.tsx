import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowLeft, CheckCircle2, Mail, Shield } from "lucide-react";
import { requestPasswordReset } from "@/api/auth";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Input";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";

interface ForgotFormValues {
  email: string;
}

export function ForgotPasswordPage() {
  const { t } = useI18n();
  const [submittedMessage, setSubmittedMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const forgotSchema = useMemo(
    () =>
      z.object({
        email: z.string().trim().email(t("forgot.emailInvalid")),
      }),
    [t]
  );

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotFormValues>({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: "" },
  });

  const onSubmit = async (values: ForgotFormValues) => {
    setErrorMsg(null);
    try {
      const res = await requestPasswordReset(values);
      setSubmittedMessage(res.message || t("forgot.sentDefault"));
    } catch (err) {
      setErrorMsg(getErrorMessage(err));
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
            {t("forgot.title")}
          </h1>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">{t("forgot.subtitle")}</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900/90">
          {submittedMessage ? (
            <div className="space-y-4 text-center">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full border border-emerald-200 bg-emerald-50 text-emerald-600 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-400">
                <CheckCircle2 className="h-6 w-6" />
              </div>
              <p className="text-sm text-slate-800 dark:text-slate-200">{submittedMessage}</p>
              <p className="text-xs text-slate-600 dark:text-slate-400">{t("forgot.sentHint")}</p>
              <div className="flex flex-col gap-2 pt-2">
                <Link to="/reset-password">
                  <Button className="w-full">{t("forgot.enterToken")}</Button>
                </Link>
                <Link to="/login">
                  <Button variant="ghost" className="w-full">
                    {t("forgot.backSignIn")}
                  </Button>
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
              {errorMsg && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-200">
                  {errorMsg}
                </div>
              )}

              <div className="space-y-1.5">
                <Label htmlFor="email">{t("forgot.emailLabel")}</Label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
                  <Input
                    id="email"
                    type="email"
                    placeholder="operador@organizacion.local"
                    className="pl-9"
                    {...register("email")}
                  />
                </div>
                {errors.email && (
                  <p className="text-xs text-rose-600 dark:text-rose-400">{errors.email.message}</p>
                )}
              </div>

              <Button type="submit" className="w-full" isLoading={isSubmitting}>
                {t("forgot.submit")}
              </Button>

              <div className="flex items-center justify-between pt-2 text-xs">
                <Link
                  to="/login"
                  className="inline-flex items-center gap-1.5 text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  {t("forgot.backToLogin")}
                </Link>
                <Link to="/reset-password" className="text-cyan-700 hover:underline dark:text-cyan-400">
                  {t("forgot.haveToken")}
                </Link>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
