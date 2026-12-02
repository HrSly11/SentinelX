import { useState, type ComponentType } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  BookOpen,
  Bot,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  Database,
  ExternalLink,
  FileSpreadsheet,
  GitBranch,
  HelpCircle,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Network,
  Radio,
  ScrollText,
  Settings,
  Shield,
  ShieldAlert,
  Siren,
  Sliders,
  Sparkles,
  Sun,
  User as UserIcon,
  Users,
  X,
} from "lucide-react";
import {
  getHealth,
  getUnreadNotificationsCount,
  listMyNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "@/api/platform";
import { useAuth } from "@/auth/AuthContext";
import { ChatAssistant } from "@/components/chatbot/ChatAssistant";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { Button } from "@/components/ui/Button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/Overlays";
import { useTheme } from "@/context/ThemeContext";
import { useModuleTracking } from "@/hooks/useModuleTracking";
import { useI18n, type TranslationKey } from "@/i18n/I18nContext";
import { cn } from "@/lib/cn";
import { formatRelativeTime } from "@/lib/format";
import { getRoleLabel } from "@/lib/labels";
import { openStreamlitAiEngine } from "@/lib/streamlit";
import type { PermissionCode } from "@/types/api";

interface NavItem {
  labelKey: TranslationKey;
  to: string;
  icon: ComponentType<{ className?: string }>;
  permission?: PermissionCode;
}

interface NavGroup {
  titleKey: TranslationKey;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    titleKey: "nav.group.operation",
    items: [
      { labelKey: "nav.dashboard", to: "/dashboard", icon: LayoutDashboard, permission: "dashboard:read" },
      { labelKey: "nav.events", to: "/events", icon: Radio, permission: "events:read" },
      { labelKey: "nav.correlations", to: "/correlations", icon: Network, permission: "correlations:read" },
      { labelKey: "nav.alerts", to: "/alerts", icon: Siren, permission: "alerts:read" },
      { labelKey: "nav.incidents", to: "/incidents", icon: ShieldAlert, permission: "incidents:read" },
    ],
  },
  {
    titleKey: "nav.group.intelligence",
    items: [
      { labelKey: "nav.ai", to: "/ai", icon: Bot, permission: "ai:read" },
      { labelKey: "nav.rules", to: "/rules", icon: GitBranch, permission: "rules:read" },
      { labelKey: "nav.iocs", to: "/iocs", icon: Sliders, permission: "iocs:read" },
    ],
  },
  {
    titleKey: "nav.group.management",
    items: [
      { labelKey: "nav.sources", to: "/sources", icon: Database, permission: "sources:read" },
      { labelKey: "nav.reports", to: "/reports", icon: FileSpreadsheet, permission: "reports:read" },
    ],
  },
  {
    titleKey: "nav.group.administration",
    items: [
      { labelKey: "nav.users", to: "/users", icon: Users, permission: "users:read" },
      { labelKey: "nav.roles", to: "/roles", icon: KeyRound, permission: "roles:read" },
      { labelKey: "nav.audit", to: "/audit", icon: ScrollText, permission: "audit:read" },
      { labelKey: "nav.sessions", to: "/sessions", icon: BookOpen, permission: "sessions:manage" },
      { labelKey: "nav.settings", to: "/settings", icon: Settings, permission: "config:read" },
      { labelKey: "nav.health", to: "/health", icon: Activity, permission: "health:read" },
    ],
  },
  {
    titleKey: "nav.group.support",
    items: [{ labelKey: "nav.help", to: "/help", icon: HelpCircle }],
  },
];

const ROUTE_TITLE_KEYS: Record<string, TranslationKey> = {
  dashboard: "route.dashboard",
  events: "route.events",
  correlations: "route.correlations",
  rules: "route.rules",
  alerts: "route.alerts",
  incidents: "route.incidents",
  ai: "route.ai",
  iocs: "route.iocs",
  sources: "route.sources",
  reports: "route.reports",
  users: "route.users",
  roles: "route.roles",
  audit: "route.audit",
  sessions: "route.sessions",
  settings: "route.settings",
  health: "route.health",
  notifications: "route.notifications",
  profile: "route.profile",
  help: "route.help",
};

export function AppShell() {
  useModuleTracking();
  const { user, logout, hasPermission } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const { language, setLanguage, t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const queryClient = useQueryClient();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [bellOpen, setBellOpen] = useState(false);

  const visibleGroups = NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => !item.permission || hasPermission(item.permission)),
  })).filter((group) => group.items.length > 0);

  const firstSegment = location.pathname.split("/").filter(Boolean)[0] ?? "dashboard";
  const currentTitleKey = ROUTE_TITLE_KEYS[firstSegment];
  const currentTitle = currentTitleKey ? t(currentTitleKey) : "SentinelX SOC";

  const healthQuery = useQuery({
    queryKey: ["health", "ping"],
    queryFn: getHealth,
    refetchInterval: 60_000,
    retry: 1,
  });

  const unreadQuery = useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn: getUnreadNotificationsCount,
    refetchInterval: 30_000,
    enabled: Boolean(user),
  });

  const recentNotificationsQuery = useQuery({
    queryKey: ["notifications", "me", "popover"],
    queryFn: () => listMyNotifications({ page: 1, page_size: 6 }),
    enabled: Boolean(user) && bellOpen,
  });

  const markOneMutation = useMutation({
    mutationFn: markNotificationRead,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const markAllMutation = useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const unreadCount = unreadQuery.data?.count ?? 0;

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const handleOpenAiEngine = (trigger: string) => {
    openStreamlitAiEngine(language, "ui", trigger);
  };

  const renderSidebarContent = (isMobile = false) => (
    <div className="flex h-full flex-col bg-white text-slate-700 dark:bg-slate-950 dark:text-slate-200">
      {/* Brand header */}
      <div className="flex h-16 items-center justify-between border-b border-slate-200 px-4 dark:border-slate-800/80">
        <Link
          to="/dashboard"
          onClick={() => isMobile && setMobileOpen(false)}
          className="flex items-center gap-2.5 overflow-hidden"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-cyan-500/40 bg-cyan-50 text-cyan-700 shadow-sm dark:bg-cyan-950/60 dark:text-cyan-400">
            <Shield className="h-4 w-4" />
          </div>
          {(!collapsed || isMobile) && (
            <div className="truncate">
              <span className="block text-sm font-bold tracking-tight text-slate-900 dark:text-slate-100">
                Sentinel<span className="text-cyan-600 dark:text-cyan-400">X</span>
              </span>
              <span className="block text-[10px] font-medium uppercase tracking-widest text-slate-500 dark:text-slate-400">
                {t("brand.subtitle")}
              </span>
            </div>
          )}
        </Link>

        {isMobile ? (
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label={t("header.closeMenu")}
            className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setCollapsed((prev) => !prev)}
            aria-label={collapsed ? t("header.expandSidebar") : t("header.collapseSidebar")}
            className="rounded-md p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-900 dark:hover:text-slate-100"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      {/* Navigation groups */}
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {visibleGroups.map((group) => (
          <div key={group.titleKey}>
            {(!collapsed || isMobile) && (
              <p className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500 dark:text-slate-500">
                {t(group.titleKey)}
              </p>
            )}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const label = t(item.labelKey);
                return (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      onClick={() => isMobile && setMobileOpen(false)}
                      title={collapsed && !isMobile ? label : undefined}
                      className={({ isActive }) =>
                        cn(
                          "flex items-center gap-3 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors",
                          isActive
                            ? "border border-cyan-300 bg-cyan-50 text-cyan-800 dark:border-cyan-500/30 dark:bg-cyan-500/15 dark:text-cyan-300"
                            : "border border-transparent text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-900 dark:hover:text-slate-100",
                          collapsed && !isMobile && "justify-center px-2"
                        )
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      {(!collapsed || isMobile) && <span className="truncate">{label}</span>}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}

        {/* Streamlit AI Engine quick link */}
        <div className="border-t border-slate-200 pt-3 dark:border-slate-800/80">
          <button
            type="button"
            onClick={() => {
              handleOpenAiEngine("sidebar_link");
              if (isMobile) setMobileOpen(false);
            }}
            title={t("nav.aiEngineTooltip")}
            className={cn(
              "flex w-full items-center gap-2.5 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-2 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 dark:border-indigo-500/30 dark:bg-indigo-950/50 dark:text-indigo-300 dark:hover:bg-indigo-900/50",
              collapsed && !isMobile && "justify-center px-2"
            )}
          >
            <Sparkles className="h-4 w-4 shrink-0" />
            {(!collapsed || isMobile) && (
              <>
                <span className="flex-1 truncate text-left">{t("nav.aiEngine")}</span>
                <ExternalLink className="h-3 w-3 shrink-0 opacity-75" />
              </>
            )}
          </button>
        </div>
      </nav>

      {/* Footer ISO indicator */}
      {(!collapsed || isMobile) && (
        <div className="border-t border-slate-200 px-4 py-3 text-[11px] text-slate-500 dark:border-slate-800/80">
          <p className="font-mono text-slate-700 dark:text-slate-400">ISO/IEC 27001 · A.8.16</p>
          <p className="truncate">{t("brand.isoFooter")}</p>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Desktop sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-slate-200 transition-all duration-200 dark:border-slate-800/90 lg:block",
          collapsed ? "w-16" : "w-64"
        )}
      >
        <div className="sticky top-0 h-screen">{renderSidebarContent(false)}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs dark:bg-slate-950/80"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-72 max-w-[85vw] border-r border-slate-200 dark:border-slate-800">
            {renderSidebarContent(true)}
          </div>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur-md dark:border-slate-800/90 dark:bg-slate-950/90 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label={t("header.openMenu")}
              className="rounded-md border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-900 lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-[11px] text-slate-500">
                <span>SentinelX</span>
                <span>/</span>
                <span className="font-mono text-slate-600 dark:text-slate-400">{firstSegment}</span>
              </div>
              <h2 className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                {currentTitle}
              </h2>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-2.5">
            {/* Quick Streamlit AI Engine Button */}
            <button
              type="button"
              onClick={() => handleOpenAiEngine("header_link")}
              title={t("nav.aiEngineTooltip")}
              className="hidden items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-medium text-indigo-700 transition hover:bg-indigo-100 dark:border-indigo-500/35 dark:bg-indigo-950/50 dark:text-indigo-300 dark:hover:bg-indigo-900/60 xl:inline-flex"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>{t("nav.aiEngineShort")}</span>
              <ExternalLink className="h-3 w-3 opacity-75" />
            </button>

            {/* Quick backend health pill */}
            <div
              onClick={() => hasPermission("health:read") && navigate("/health")}
              className={cn(
                "hidden items-center gap-2 rounded-full border px-3 py-1 text-xs md:flex",
                healthQuery.isError
                  ? "border-rose-300 bg-rose-50 text-rose-700 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-300"
                  : "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/30 dark:text-emerald-300",
                hasPermission("health:read") && "cursor-pointer hover:opacity-90"
              )}
            >
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  healthQuery.isError ? "bg-rose-500" : "bg-emerald-500 dark:bg-emerald-400 animate-pulse"
                )}
              />
              <span>{healthQuery.isError ? t("header.apiDown") : t("header.apiOk")}</span>
            </div>

            {/* Language switcher pill (ES | EN) */}
            <div
              role="group"
              aria-label={t("header.languageLabel")}
              className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-[11px] font-semibold dark:border-slate-800 dark:bg-slate-900"
            >
              <button
                type="button"
                onClick={() => setLanguage("es", "ui")}
                aria-pressed={language === "es"}
                className={cn(
                  "rounded-md px-2 py-1 transition",
                  language === "es"
                    ? "bg-white text-cyan-700 shadow-xs dark:bg-slate-800 dark:text-cyan-300"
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
                    ? "bg-white text-cyan-700 shadow-xs dark:bg-slate-800 dark:text-cyan-300"
                    : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                )}
              >
                EN
              </button>
            </div>

            {/* Theme toggle button */}
            <button
              type="button"
              onClick={toggleTheme}
              title={isDark ? t("header.switchToLight") : t("header.switchToDark")}
              aria-label={isDark ? t("header.switchToLight") : t("header.switchToDark")}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 transition hover:border-slate-300 hover:text-cyan-700 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-300 dark:hover:border-slate-700 dark:hover:text-cyan-300"
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* Notification Bell Popover */}
            <Popover open={bellOpen} onOpenChange={setBellOpen}>
              <PopoverTrigger asChild>
                <button
                  type="button"
                  aria-label={t("header.notifications")}
                  className="relative inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 transition hover:border-slate-300 hover:text-cyan-700 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-300 dark:hover:border-slate-700 dark:hover:text-cyan-300"
                >
                  <Bell className="h-4 w-4" />
                  {unreadCount > 0 && (
                    <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-cyan-600 px-1 font-mono text-[10px] font-bold text-white dark:bg-cyan-500 dark:text-slate-950">
                      {unreadCount > 99 ? "99+" : unreadCount}
                    </span>
                  )}
                </button>
              </PopoverTrigger>
              <PopoverContent align="end" className="w-80 sm:w-96">
                <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
                  <div>
                    <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {t("header.recentNotifications")}
                    </p>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      {t("header.unreadCount", { count: unreadCount })}
                    </p>
                  </div>
                  {unreadCount > 0 && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-7 px-2 text-xs text-cyan-700 dark:text-cyan-300"
                      onClick={() => markAllMutation.mutate()}
                    >
                      <CheckCheck className="h-3.5 w-3.5" />
                      {t("header.markAllRead")}
                    </Button>
                  )}
                </div>

                <div className="max-h-80 divide-y divide-slate-200 overflow-y-auto dark:divide-slate-800/80">
                  {(recentNotificationsQuery.data?.items ?? []).length === 0 ? (
                    <div className="px-4 py-8 text-center text-xs text-slate-500 dark:text-slate-400">
                      {t("header.noNotifications")}
                    </div>
                  ) : (
                    recentNotificationsQuery.data?.items.map((notif) => (
                      <div
                        key={notif.id}
                        className={cn(
                          "px-4 py-3 text-xs transition hover:bg-slate-50 dark:hover:bg-slate-800/50",
                          !notif.is_read && "bg-cyan-50/70 dark:bg-cyan-950/20"
                        )}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <span className="font-medium text-slate-900 dark:text-slate-100">
                            {notif.title}
                          </span>
                          <SeverityBadge severity={notif.severity} />
                        </div>
                        <p className="mt-1 line-clamp-2 text-slate-600 dark:text-slate-400">
                          {notif.message}
                        </p>
                        <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                          <span>{formatRelativeTime(notif.created_at)}</span>
                          {!notif.is_read && (
                            <button
                              type="button"
                              onClick={() => markOneMutation.mutate(notif.id)}
                              className="font-medium text-cyan-700 hover:underline dark:text-cyan-400"
                            >
                              {t("header.markRead")}
                            </button>
                          )}
                        </div>
                      </div>
                    ))
                  )}
                </div>

                <div className="border-t border-slate-200 p-2 text-center dark:border-slate-800">
                  <Link
                    to="/notifications"
                    onClick={() => setBellOpen(false)}
                    className="block rounded-md py-1.5 text-xs font-medium text-cyan-700 hover:bg-slate-100 dark:text-cyan-400 dark:hover:bg-slate-800"
                  >
                    {t("header.viewAllNotifications")}
                  </Link>
                </div>
              </PopoverContent>
            </Popover>

            {/* User dropdown */}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  type="button"
                  className="flex items-center gap-2.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-left transition hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900/80 dark:hover:border-slate-700"
                >
                  <div className="flex h-7 w-7 items-center justify-center rounded-md bg-cyan-100 font-mono text-xs font-bold text-cyan-800 dark:bg-cyan-500/20 dark:text-cyan-300">
                    {(user?.full_name || user?.username || "U").slice(0, 2).toUpperCase()}
                  </div>
                  <div className="hidden max-w-[160px] md:block">
                    <p className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {user?.full_name || user?.username}
                    </p>
                    <p className="truncate text-[10px] text-slate-500 dark:text-slate-400">
                      {(user?.roles ?? []).map((r) => getRoleLabel(r, language)).join(", ") ||
                        t("header.userFallback")}
                    </p>
                  </div>
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <div className="px-2.5 py-2">
                  <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                    {user?.full_name}
                  </p>
                  <p className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                    @{user?.username}
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {(user?.roles ?? []).map((role) => (
                      <span
                        key={role}
                        className="rounded border border-cyan-200 bg-cyan-50 px-1.5 py-0.5 text-[10px] font-medium text-cyan-800 dark:border-cyan-800/60 dark:bg-cyan-950/60 dark:text-cyan-300"
                      >
                        {getRoleLabel(role, language)}
                      </span>
                    ))}
                  </div>
                </div>
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => navigate("/profile")}>
                  <UserIcon className="h-3.5 w-3.5 text-slate-500 dark:text-slate-400" />
                  {t("header.myProfile")}
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => navigate("/notifications")}>
                  <Bell className="h-3.5 w-3.5 text-slate-500 dark:text-slate-400" />
                  {t("header.myNotifications")}
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  className="text-rose-600 focus:text-rose-700 dark:text-rose-300 dark:focus:text-rose-200"
                  onSelect={() => void handleLogout()}
                >
                  <LogOut className="h-3.5 w-3.5" />
                  {t("header.logout")}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        {/* Page outlet */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-[1600px]">
            <Outlet />
          </div>
        </main>
      </div>

      {/* Floating Voice & Text Command Chatbot */}
      <ChatAssistant />
    </div>
  );
}
