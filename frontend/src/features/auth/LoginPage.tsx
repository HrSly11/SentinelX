import { useMemo, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import {
  ChevronDown,
  ChevronUp,
  KeyRound,
  Lock,
  Moon,
  Shield,
  Sun,
  Terminal,
  User,
} from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/auth/AuthContext";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Input";
import { useTheme } from "@/context/ThemeContext";
import { useI18n, type TranslationKey } from "@/i18n/I18nContext";
import { cn } from "@/lib/cn";
import { getErrorMessage } from "@/lib/errors";
import { getRoleLabel } from "@/lib/labels";

interface LoginFormValues {
  username: string;
  password: string;
}

const DEMO_ACCOUNTS: Array<{
  roleKey: string;
  username: string;
  password: string;
  descKey: TranslationKey;
}> = [
  { roleKey: "admin", username: "admin", password: "Admin#2026!", descKey: "login.demo.adminDesc" },
  {
    roleKey: "soc_analyst",
    username: "analista",
    password: "Analista#2026!",
    descKey: "login.demo.analystDesc",
  },
  {
    roleKey: "supervisor",
    username: "supervisor",
    password: "Supervisor#2026!",
    descKey: "login.demo.supervisorDesc",
  },
  {
    roleKey: "auditor",
    username: "auditor",
    password: "Auditor#2026!",
    descKey: "login.demo.auditorDesc",
  },
];

export function LoginPage() {
  const { user, login } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const { language, setLanguage, t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const [serverError, setServerError] = useState<string | null>(null);
  const [showDemo, setShowDemo] = useState(false);

  const fromPath =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ?? "/dashboard";

  const loginSchema = useMemo(
    () =>
      z.object({
        username: z.string().trim().min(1, t("login.usernameRequired")),
        password: z.string().min(1, t("login.passwordRequired")),
      }),
    [t]
  );

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { username: "", password: "" },
  });

  if (user) {
    return <Navigate to={fromPath} replace />;
  }

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const me = await login(values);
      toast.success(t("login.successToast", { name: me.full_name || me.username }));
      navigate(fromPath, { replace: true });
    } catch (err) {
      const msg = getErrorMessage(err, t("login.errorFallback"));
      setServerError(msg);
    }
  };

  const fillDemoAccount = (username: string, password: string) => {
    setValue("username", username, { shouldValidate: true });
    setValue("password", password, { shouldValidate: true });
    setServerError(null);
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-slate-50 px-4 py-10 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-cyan-100/70 via-slate-50 to-slate-50 dark:from-cyan-950/30 dark:via-slate-950 dark:to-slate-950" />

      {/* Top-right Theme & Language Controls */}
      <div className="fixed right-4 top-4 z-20 flex items-center gap-2">
        <div
          role="group"
          aria-label={t("header.languageLabel")}
          className="inline-flex items-center rounded-lg border border-slate-200 bg-white/90 p-0.5 text-[11px] font-semibold shadow-sm backdrop-blur dark:border-slate-800 dark:bg-slate-900/90"
        >
          <button
            type="button"
            onClick={() => setLanguage("es", "ui")}
            aria-pressed={language === "es"}
            className={cn(
              "rounded-md px-2 py-1 transition",
              language === "es"
                ? "bg-slate-100 text-cyan-700 dark:bg-slate-800 dark:text-cyan-300"
                : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
            )}
          >
            ES
          </button>
          <button
            type="button"
            onClick={() => setLanguage("en", "ui")}
            aria-pressed={language === "en"}
            className={cn(
              "rounded-md px-2 py-1 transition",
              language === "en"
                ? "bg-slate-100 text-cyan-700 dark:bg-slate-800 dark:text-cyan-300"
                : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
            )}
          >
            EN
          </button>
        </div>

        <button
          type="button"
          onClick={toggleTheme}
          title={isDark ? t("header.switchToLight") : t("header.switchToDark")}
          aria-label={isDark ? t("header.switchToLight") : t("header.switchToDark")}
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white/90 text-slate-600 shadow-sm backdrop-blur transition hover:border-slate-300 hover:text-cyan-700 dark:border-slate-800 dark:bg-slate-900/90 dark:text-slate-300 dark:hover:border-slate-700 dark:hover:text-cyan-300"
        >
          {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>
      </div>

      <div className="relative z-10 w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-cyan-500/40 bg-cyan-50 text-cyan-700 shadow-lg shadow-cyan-900/10 dark:bg-cyan-950/50 dark:text-cyan-400 dark:shadow-cyan-950/60">
            <Shield className="h-7 w-7" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Sentinel<span className="text-cyan-600 dark:text-cyan-400">X</span>
          </h1>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">{t("login.tagline")}</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white/95 p-6 shadow-xl backdrop-blur-md dark:border-slate-800/90 dark:bg-slate-900/85 dark:shadow-2xl sm:p-8">
          <div className="mb-6">
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              {t("login.title")}
            </h2>
            <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
              {t("login.subtitle")}
            </p>
          </div>

          {serverError && (
            <div
              role="alert"
              className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-200"
            >
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div className="space-y-1.5">
              <Label htmlFor="username">{t("login.usernameLabel")}</Label>
              <div className="relative">
                <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
                <Input
                  id="username"
                  autoComplete="username"
                  placeholder={t("login.usernamePlaceholder")}
                  className="pl-9"
                  {...register("username")}
                />
              </div>
              {errors.username && (
                <p className="text-xs text-rose-600 dark:text-rose-400">{errors.username.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label htmlFor="password">{t("login.passwordLabel")}</Label>
                <Link
                  to="/forgot-password"
                  className="text-xs font-medium text-cyan-700 hover:text-cyan-600 hover:underline dark:text-cyan-400 dark:hover:text-cyan-300"
                >
                  {t("login.forgotPassword")}
                </Link>
              </div>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="••••••••••"
                  className="pl-9"
                  {...register("password")}
                />
              </div>
              {errors.password && (
                <p className="text-xs text-rose-600 dark:text-rose-400">{errors.password.message}</p>
              )}
            </div>

            <Button type="submit" className="w-full" size="lg" isLoading={isSubmitting}>
              <KeyRound className="h-4 w-4" />
              {t("login.submit")}
            </Button>
          </form>

          {/* Collapsible DEMO helper */}
          <div className="mt-6 border-t border-slate-200 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setShowDemo((prev) => !prev)}
              className="flex w-full items-center justify-between rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-left text-xs text-amber-800 transition hover:bg-amber-100/70 dark:border-amber-800/40 dark:bg-amber-950/20 dark:text-amber-200 dark:hover:bg-amber-950/35"
            >
              <span className="flex items-center gap-2 font-medium">
                <Terminal className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400" />
                {t("login.demoToggle")}
              </span>
              {showDemo ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>

            {showDemo && (
              <div className="mt-2.5 space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/80">
                <p className="text-[11px] text-slate-600 dark:text-slate-400">
                  {t("login.demoHelp")}
                </p>
                <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                  {DEMO_ACCOUNTS.map((acc) => (
                    <button
                      key={acc.username}
                      type="button"
                      onClick={() => fillDemoAccount(acc.username, acc.password)}
                      className="flex flex-col rounded-md border border-slate-200 bg-white p-2 text-left transition hover:border-cyan-500 hover:bg-cyan-50/50 dark:border-slate-800 dark:bg-slate-900/90 dark:hover:border-cyan-600/60 dark:hover:bg-slate-800"
                    >
                      <span className="text-xs font-semibold text-cyan-700 dark:text-cyan-300">
                        {getRoleLabel(acc.roleKey, language)}
                      </span>
                      <span className="font-mono text-[11px] text-slate-700 dark:text-slate-300">
                        {acc.username} / {acc.password}
                      </span>
                      <span className="mt-0.5 text-[10px] text-slate-500">{t(acc.descKey)}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
