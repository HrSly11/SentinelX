import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { Toaster } from "sonner";
import { Compass } from "lucide-react";
import { AuthProvider } from "@/auth/AuthContext";
import { RequireAuth } from "@/auth/RequireAuth";
import { RequirePermission } from "@/auth/RequirePermission";
import { AppShell } from "@/components/layout/AppShell";
import { ThemeProvider, useTheme } from "@/context/ThemeContext";
import { I18nProvider, useI18n } from "@/i18n/I18nContext";
import { RolesPage } from "@/features/admin/RolesPage";
import { UsersPage } from "@/features/admin/UsersPage";
import { AiPage } from "@/features/ai/AiPage";
import { AuditPage } from "@/features/audit/AuditPage";
import { ForgotPasswordPage } from "@/features/auth/ForgotPasswordPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { ProfilePage } from "@/features/auth/ProfilePage";
import { ResetPasswordPage } from "@/features/auth/ResetPasswordPage";
import { AlertDetailPage } from "@/features/cases/AlertDetailPage";
import { AlertsPage } from "@/features/cases/AlertsPage";
import { IncidentDetailPage } from "@/features/cases/IncidentDetailPage";
import { IncidentsPage } from "@/features/cases/IncidentsPage";
import { CorrelationDetailPage } from "@/features/correlations/CorrelationDetailPage";
import { CorrelationsPage } from "@/features/correlations/CorrelationsPage";
import { RulesPage } from "@/features/correlations/RulesPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { EventsPage } from "@/features/events/EventsPage";
import { IocsPage } from "@/features/iocs/IocsPage";
import { AdminSessionsPage } from "@/features/platform/AdminSessionsPage";
import { HealthPage } from "@/features/platform/HealthPage";
import { HelpPage } from "@/features/platform/HelpPage";
import { NotificationsPage } from "@/features/platform/NotificationsPage";
import { SettingsPage } from "@/features/platform/SettingsPage";
import { ReportsPage } from "@/features/reports/ReportsPage";
import { SourcesPage } from "@/features/sources/SourcesPage";

function NotFoundPage() {
  const { t } = useI18n();
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <Compass className="mb-3 h-10 w-10 text-cyan-600 dark:text-cyan-400" />
      <p className="font-mono text-xs uppercase tracking-widest text-slate-500">Error 404</p>
      <h1 className="mt-1 text-xl font-semibold text-slate-900 dark:text-slate-100">
        {t("common.notFoundTitle")}
      </h1>
      <p className="mt-1 max-w-md text-xs text-slate-600 dark:text-slate-400">
        {t("common.notFoundDesc")}
      </p>
      <Link
        to="/dashboard"
        className="mt-5 rounded-md bg-cyan-600 px-4 py-2 text-sm font-semibold text-white hover:bg-cyan-500 dark:bg-cyan-500 dark:text-slate-950 dark:hover:bg-cyan-400"
      >
        {t("common.backToDashboard")}
      </Link>
    </div>
  );
}

function AppToaster() {
  const { theme } = useTheme();
  return <Toaster theme={theme} position="top-right" richColors closeButton />;
}

export function AppRoutes() {
  return (
    <Routes>
      {/* Public routes */}
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      {/* Authenticated shell */}
      <Route
        element={
          <RequireAuth>
            <AppShell />
          </RequireAuth>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route
          path="/dashboard"
          element={
            <RequirePermission permission="dashboard:read">
              <DashboardPage />
            </RequirePermission>
          }
        />
        <Route
          path="/events"
          element={
            <RequirePermission permission="events:read">
              <EventsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/events/:id"
          element={
            <RequirePermission permission="events:read">
              <EventsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/correlations"
          element={
            <RequirePermission permission="correlations:read">
              <CorrelationsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/correlations/:id"
          element={
            <RequirePermission permission="correlations:read">
              <CorrelationDetailPage />
            </RequirePermission>
          }
        />
        <Route
          path="/rules"
          element={
            <RequirePermission permission="rules:read">
              <RulesPage />
            </RequirePermission>
          }
        />
        <Route
          path="/alerts"
          element={
            <RequirePermission permission="alerts:read">
              <AlertsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/alerts/:id"
          element={
            <RequirePermission permission="alerts:read">
              <AlertDetailPage />
            </RequirePermission>
          }
        />
        <Route
          path="/incidents"
          element={
            <RequirePermission permission="incidents:read">
              <IncidentsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/incidents/:id"
          element={
            <RequirePermission permission="incidents:read">
              <IncidentDetailPage />
            </RequirePermission>
          }
        />
        <Route
          path="/ai"
          element={
            <RequirePermission permission="ai:read">
              <AiPage />
            </RequirePermission>
          }
        />
        <Route
          path="/iocs"
          element={
            <RequirePermission permission="iocs:read">
              <IocsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/sources"
          element={
            <RequirePermission permission="sources:read">
              <SourcesPage />
            </RequirePermission>
          }
        />
        <Route
          path="/reports"
          element={
            <RequirePermission permission="reports:read">
              <ReportsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/users"
          element={
            <RequirePermission permission="users:read">
              <UsersPage />
            </RequirePermission>
          }
        />
        <Route
          path="/roles"
          element={
            <RequirePermission permission="roles:read">
              <RolesPage />
            </RequirePermission>
          }
        />
        <Route
          path="/audit"
          element={
            <RequirePermission permission="audit:read">
              <AuditPage />
            </RequirePermission>
          }
        />
        <Route
          path="/sessions"
          element={
            <RequirePermission permission="sessions:manage">
              <AdminSessionsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/settings"
          element={
            <RequirePermission permission="config:read">
              <SettingsPage />
            </RequirePermission>
          }
        />
        <Route
          path="/health"
          element={
            <RequirePermission permission="health:read">
              <HealthPage />
            </RequirePermission>
          }
        />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/help" element={<HelpPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <I18nProvider>
        <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AuthProvider>
            <AppRoutes />
            <AppToaster />
          </AuthProvider>
        </BrowserRouter>
      </I18nProvider>
    </ThemeProvider>
  );
}
export default App;
