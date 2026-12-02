import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Flame,
  Gauge,
  Network,
  Radio,
  RefreshCw,
  ShieldAlert,
  Siren,
} from "lucide-react";
import { getDashboardSummary } from "@/api/dashboard";
import { PageHeader } from "@/components/common/PageHeader";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import {
  CorrelationStatusBadge,
  RiskScoreBadge,
  ServiceStatusBadge,
} from "@/components/common/StatusBadge";
import { EmptyState, ErrorState } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Skeleton,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/Surface";
import { useTheme } from "@/context/ThemeContext";
import { useI18n } from "@/i18n/I18nContext";
import {
  formatBucketDate,
  formatNumber,
  formatRelativeTime,
  toIsoFromLocalInput,
  toLocalDateTimeInputValue,
} from "@/lib/format";
import {
  SEVERITY_HEX_COLORS,
  getCaseStatusLabel,
  getGroupKeyTypeLabel,
  getServiceNameLabel,
  getSeverityLabel,
  getSourceTypeLabel,
} from "@/lib/labels";
import {
  CASE_STATUSES,
  SEVERITIES,
  SOURCE_TYPES,
  type CaseStatus,
  type Severity,
  type SourceType,
} from "@/types/api";

type RangePreset = "24h" | "7d" | "30d" | "custom";

export function DashboardPage() {
  const navigate = useNavigate();
  const { isDark } = useTheme();
  const { language, t } = useI18n();
  const [preset, setPreset] = useState<RangePreset>("24h");
  const [customFrom, setCustomFrom] = useState(() =>
    toLocalDateTimeInputValue(new Date(Date.now() - 24 * 3600 * 1000))
  );
  const [customTo, setCustomTo] = useState(() => toLocalDateTimeInputValue(new Date()));
  const [sourceType, setSourceType] = useState<SourceType | "">("");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [status, setStatus] = useState<CaseStatus | "">("");

  const chartColors = useMemo(
    () => ({
      grid: isDark ? "#1e293b" : "#e2e8f0",
      axis: isDark ? "#94a3b8" : "#475569",
      axisMuted: isDark ? "#64748b" : "#64748b",
      tooltipBg: isDark ? "#0f172a" : "#ffffff",
      tooltipBorder: isDark ? "#1e293b" : "#cbd5e1",
      tooltipText: isDark ? "#f1f5f9" : "#0f172a",
    }),
    [isDark]
  );

  const tooltipStyle = useMemo(
    () => ({
      backgroundColor: chartColors.tooltipBg,
      borderColor: chartColors.tooltipBorder,
      color: chartColors.tooltipText,
      borderRadius: "0.5rem",
      fontSize: "12px",
    }),
    [chartColors]
  );

  const dateRange = useMemo(() => {
    if (preset === "custom") {
      return {
        date_from: toIsoFromLocalInput(customFrom),
        date_to: toIsoFromLocalInput(customTo),
      };
    }
    const now = new Date();
    const hours = preset === "24h" ? 24 : preset === "7d" ? 24 * 7 : 24 * 30;
    const from = new Date(now.getTime() - hours * 3600 * 1000);
    return {
      date_from: from.toISOString(),
      date_to: now.toISOString(),
    };
  }, [preset, customFrom, customTo]);

  const summaryQuery = useQuery({
    queryKey: ["dashboard", "summary", preset, dateRange, sourceType, severity, status],
    queryFn: () =>
      getDashboardSummary({
        ...dateRange,
        source_type: sourceType || undefined,
        severity: severity || undefined,
        status: status || undefined,
      }),
  });

  const data = summaryQuery.data;
  const showDateInBucket = preset !== "24h";

  const timelineData = useMemo(
    () =>
      (data?.events_timeline ?? []).map((item) => ({
        ...item,
        label: formatBucketDate(item.bucket, showDateInBucket),
      })),
    [data?.events_timeline, showDateInBucket, language]
  );

  const riskChartData = useMemo(
    () =>
      (data?.risk_distribution ?? []).map((item) => ({
        severity: item.severity,
        label: getSeverityLabel(item.severity, language),
        count: item.count,
        color: SEVERITY_HEX_COLORS[item.severity as Severity] ?? "#64748b",
      })),
    [data?.risk_distribution, language]
  );

  const alertsStatusData = useMemo(
    () =>
      (data?.alerts_by_status ?? []).map((item) => ({
        status: item.status,
        label: getCaseStatusLabel(item.status, language),
        count: item.count,
      })),
    [data?.alerts_by_status, language]
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("dashboard.title")}
        description={t("dashboard.description")}
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void summaryQuery.refetch()}
            isLoading={summaryQuery.isFetching}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            {t("dashboard.refresh")}
          </Button>
        }
      />

      {/* Filter bar */}
      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="space-y-1.5 lg:col-span-2">
            <Label>{t("dashboard.timeWindow")}</Label>
            <div className="flex flex-wrap gap-1.5">
              {(
                [
                  { id: "24h", label: t("dashboard.preset24h") },
                  { id: "7d", label: t("dashboard.preset7d") },
                  { id: "30d", label: t("dashboard.preset30d") },
                  { id: "custom", label: t("dashboard.presetCustom") },
                ] as const
              ).map((item) => (
                <Button
                  key={item.id}
                  type="button"
                  size="sm"
                  variant={preset === item.id ? "primary" : "outline"}
                  onClick={() => setPreset(item.id)}
                >
                  {item.label}
                </Button>
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="dash-source">{t("dashboard.sourceType")}</Label>
            <Select
              id="dash-source"
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value as SourceType | "")}
            >
              <option value="">{t("common.allSources")}</option>
              {SOURCE_TYPES.map((st) => (
                <option key={st} value={st}>
                  {getSourceTypeLabel(st, language)}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="dash-severity">{t("dashboard.severity")}</Label>
            <Select
              id="dash-severity"
              value={severity}
              onChange={(e) => setSeverity(e.target.value as Severity | "")}
            >
              <option value="">{t("common.allSeverities")}</option>
              {SEVERITIES.map((sev) => (
                <option key={sev} value={sev}>
                  {getSeverityLabel(sev, language)}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="dash-status">{t("dashboard.caseStatus")}</Label>
            <Select
              id="dash-status"
              value={status}
              onChange={(e) => setStatus(e.target.value as CaseStatus | "")}
            >
              <option value="">{t("common.allStatuses")}</option>
              {CASE_STATUSES.map((cs) => (
                <option key={cs} value={cs}>
                  {getCaseStatusLabel(cs, language)}
                </option>
              ))}
            </Select>
          </div>
        </div>

        {preset === "custom" && (
          <div className="mt-3 grid gap-3 border-t border-slate-200 pt-3 dark:border-slate-800/80 sm:grid-cols-2 lg:max-w-xl">
            <div className="space-y-1">
              <Label htmlFor="dash-from">{t("common.from")}</Label>
              <Input
                id="dash-from"
                type="datetime-local"
                value={customFrom}
                onChange={(e) => setCustomFrom(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="dash-to">{t("common.to")}</Label>
              <Input
                id="dash-to"
                type="datetime-local"
                value={customTo}
                onChange={(e) => setCustomTo(e.target.value)}
              />
            </div>
          </div>
        )}
      </Card>

      {summaryQuery.isLoading ? (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
            {Array.from({ length: 7 }).map((_, i) => (
              <Skeleton key={i} className="h-24 w-full" />
            ))}
          </div>
          <Skeleton className="h-80 w-full" />
        </div>
      ) : summaryQuery.isError || !data ? (
        <ErrorState error={summaryQuery.error} onRetry={() => void summaryQuery.refetch()} />
      ) : (
        <>
          {/* Service health strip */}
          {data.services.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 shadow-sm dark:border-slate-800/90 dark:bg-slate-900/60">
              <span className="mr-1 flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-400">
                <Activity className="h-3.5 w-3.5 text-cyan-600 dark:text-cyan-400" />
                {t("dashboard.services")}
              </span>
              {data.services.map((svc) => (
                <div
                  key={svc.name}
                  className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs dark:border-slate-800 dark:bg-slate-950/70"
                >
                  <span className="font-medium text-slate-800 dark:text-slate-200">
                    {getServiceNameLabel(svc.name, language)}
                  </span>
                  <ServiceStatusBadge status={svc.status} />
                  {svc.latency_ms !== null && (
                    <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      {Math.round(svc.latency_ms)} ms
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* 7 KPI Cards */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
            <Card className="p-4">
              <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                <span className="text-xs font-medium">{t("dashboard.kpi.totalEvents")}</span>
                <Radio className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
              </div>
              <p className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-slate-100">
                {formatNumber(data.kpis.total_events)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                {t("dashboard.kpi.duplicatesFiltered", {
                  count: formatNumber(data.kpis.duplicate_events),
                })}
              </p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                <span className="text-xs font-medium">{t("dashboard.kpi.correlatedEvents")}</span>
                <Network className="h-4 w-4 text-sky-600 dark:text-sky-400" />
              </div>
              <p className="mt-2 font-mono text-2xl font-bold text-sky-700 dark:text-sky-300">
                {formatNumber(data.kpis.correlated_events)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                {t("dashboard.kpi.multiSourceCross")}
              </p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                <span className="text-xs font-medium">{t("dashboard.kpi.correlations")}</span>
                <Activity className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
              </div>
              <p className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-slate-100">
                {formatNumber(data.kpis.correlations)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                {t("dashboard.kpi.clustersDetected")}
              </p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                <span className="text-xs font-medium">{t("dashboard.kpi.openAlerts")}</span>
                <Siren className="h-4 w-4 text-amber-600 dark:text-amber-400" />
              </div>
              <p className="mt-2 font-mono text-2xl font-bold text-amber-700 dark:text-amber-300">
                {formatNumber(data.kpis.open_alerts)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                {t("dashboard.kpi.ofTotalPeriod", { count: formatNumber(data.kpis.alerts) })}
              </p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                <span className="text-xs font-medium">{t("dashboard.kpi.pendingIncidents")}</span>
                <ShieldAlert className="h-4 w-4 text-orange-600 dark:text-orange-400" />
              </div>
              <p className="mt-2 font-mono text-2xl font-bold text-orange-700 dark:text-orange-300">
                {formatNumber(data.kpis.pending_incidents)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                {t("dashboard.kpi.activeAttention")}
              </p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                <span className="text-xs font-medium">{t("dashboard.kpi.criticalIncidents")}</span>
                <Flame className="h-4 w-4 text-rose-600 dark:text-rose-400" />
              </div>
              <p className="mt-2 font-mono text-2xl font-bold text-rose-600 dark:text-rose-400">
                {formatNumber(data.kpis.critical_incidents)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">{t("dashboard.kpi.maxPriority")}</p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                <span className="text-xs font-medium">{t("dashboard.kpi.meanRisk")}</span>
                <Gauge className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
              </div>
              <p className="mt-2 font-mono text-2xl font-bold text-cyan-700 dark:text-cyan-300">
                {data.kpis.mean_risk_score.toFixed(1)}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">{t("dashboard.kpi.scale0100")}</p>
            </Card>
          </div>

          {/* Stacked Area Timeline + Events by Source */}
          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>{t("dashboard.chart.timelineTitle")}</CardTitle>
                <CardDescription>{t("dashboard.chart.timelineDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                {timelineData.length === 0 ? (
                  <EmptyState
                    title={t("dashboard.chart.timelineEmptyTitle")}
                    description={t("dashboard.chart.timelineEmptyDesc")}
                  />
                ) : (
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={timelineData}>
                        <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" />
                        <XAxis dataKey="label" stroke={chartColors.axis} fontSize={11} />
                        <YAxis stroke={chartColors.axis} fontSize={11} allowDecimals={false} />
                        <RechartsTooltip contentStyle={tooltipStyle} />
                        <Area
                          type="monotone"
                          dataKey="critical"
                          name={getSeverityLabel("critical", language)}
                          stackId="1"
                          stroke={SEVERITY_HEX_COLORS.critical}
                          fill={SEVERITY_HEX_COLORS.critical}
                          fillOpacity={0.65}
                        />
                        <Area
                          type="monotone"
                          dataKey="high"
                          name={getSeverityLabel("high", language)}
                          stackId="1"
                          stroke={SEVERITY_HEX_COLORS.high}
                          fill={SEVERITY_HEX_COLORS.high}
                          fillOpacity={0.55}
                        />
                        <Area
                          type="monotone"
                          dataKey="medium"
                          name={getSeverityLabel("medium", language)}
                          stackId="1"
                          stroke={SEVERITY_HEX_COLORS.medium}
                          fill={SEVERITY_HEX_COLORS.medium}
                          fillOpacity={0.45}
                        />
                        <Area
                          type="monotone"
                          dataKey="low"
                          name={getSeverityLabel("low", language)}
                          stackId="1"
                          stroke={SEVERITY_HEX_COLORS.low}
                          fill={SEVERITY_HEX_COLORS.low}
                          fillOpacity={0.35}
                        />
                        <Area
                          type="monotone"
                          dataKey="info"
                          name={getSeverityLabel("info", language)}
                          stackId="1"
                          stroke={SEVERITY_HEX_COLORS.info}
                          fill={SEVERITY_HEX_COLORS.info}
                          fillOpacity={0.25}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>{t("dashboard.chart.bySourceTitle")}</CardTitle>
                <CardDescription>{t("dashboard.chart.bySourceDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                {data.events_by_source.length === 0 ? (
                  <EmptyState title={t("dashboard.chart.bySourceEmpty")} />
                ) : (
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.events_by_source} layout="vertical">
                        <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" />
                        <XAxis
                          type="number"
                          stroke={chartColors.axis}
                          fontSize={11}
                          allowDecimals={false}
                        />
                        <YAxis
                          type="category"
                          dataKey="source_name"
                          stroke={chartColors.axis}
                          fontSize={11}
                          width={110}
                        />
                        <RechartsTooltip contentStyle={tooltipStyle} />
                        <Bar
                          dataKey="count"
                          name={t("dashboard.chart.eventsSeries")}
                          fill={isDark ? "#06b6d4" : "#0891b2"}
                          radius={[0, 4, 4, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Risk Distribution + Alerts by Status + Recent Correlations */}
          <div className="grid gap-6 lg:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>{t("dashboard.chart.riskTitle")}</CardTitle>
                <CardDescription>{t("dashboard.chart.riskDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                {riskChartData.length === 0 ? (
                  <EmptyState title={t("dashboard.chart.riskEmpty")} />
                ) : (
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={riskChartData}>
                        <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" />
                        <XAxis dataKey="label" stroke={chartColors.axis} fontSize={11} />
                        <YAxis stroke={chartColors.axis} fontSize={11} allowDecimals={false} />
                        <RechartsTooltip contentStyle={tooltipStyle} />
                        <Bar
                          dataKey="count"
                          name={t("dashboard.chart.eventsSeries")}
                          radius={[4, 4, 0, 0]}
                        >
                          {riskChartData.map((entry, index) => (
                            <Cell key={`cell-${index}`} fill={entry.color} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>{t("dashboard.chart.alertsStatusTitle")}</CardTitle>
                <CardDescription>{t("dashboard.chart.alertsStatusDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                {alertsStatusData.length === 0 ? (
                  <EmptyState title={t("dashboard.chart.alertsStatusEmpty")} />
                ) : (
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={alertsStatusData}>
                        <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" />
                        <XAxis dataKey="label" stroke={chartColors.axis} fontSize={11} />
                        <YAxis stroke={chartColors.axis} fontSize={11} allowDecimals={false} />
                        <RechartsTooltip contentStyle={tooltipStyle} />
                        <Bar
                          dataKey="count"
                          name={t("dashboard.chart.alertsSeries")}
                          fill={isDark ? "#38bdf8" : "#0284c7"}
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle>{t("dashboard.recentCorrTitle")}</CardTitle>
                  <CardDescription>{t("dashboard.recentCorrDesc")}</CardDescription>
                </div>
                <Link
                  to="/correlations"
                  className="inline-flex items-center gap-1 text-xs font-medium text-cyan-700 hover:underline dark:text-cyan-400"
                >
                  {t("dashboard.viewAll")}
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              </CardHeader>
              <CardContent className="space-y-2">
                {data.recent_correlations.length === 0 ? (
                  <EmptyState title={t("dashboard.recentCorrEmpty")} />
                ) : (
                  data.recent_correlations.slice(0, 5).map((corr) => (
                    <button
                      key={corr.id}
                      type="button"
                      onClick={() => navigate(`/correlations/${corr.id}`)}
                      className="flex w-full flex-col gap-1.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-left transition hover:border-cyan-500/60 hover:bg-slate-100/80 dark:border-slate-800 dark:bg-slate-950/60 dark:hover:border-cyan-600/50 dark:hover:bg-slate-900"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                          {corr.rule_name || corr.summary}
                        </span>
                        <SeverityBadge severity={corr.severity} />
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600 dark:text-slate-400">
                        <span className="font-mono text-cyan-700 dark:text-cyan-300">
                          {getGroupKeyTypeLabel(corr.group_key_type, language)}: {corr.group_key_value}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <CorrelationStatusBadge status={corr.status} />
                          <span>{formatRelativeTime(corr.created_at)}</span>
                        </div>
                      </div>
                    </button>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          {/* Top IPs & Suspicious Users Tables */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>{t("dashboard.topIpsTitle")}</CardTitle>
                <CardDescription>{t("dashboard.topIpsDesc")}</CardDescription>
              </CardHeader>
              <CardContent className="p-0">
                {data.top_ips.length === 0 ? (
                  <EmptyState title={t("dashboard.topIpsEmpty")} />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t("dashboard.col.srcIp")}</TableHead>
                        <TableHead>{t("dashboard.col.events")}</TableHead>
                        <TableHead>{t("dashboard.col.sources")}</TableHead>
                        <TableHead>{t("dashboard.col.maxSeverity")}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.top_ips.map((row) => (
                        <TableRow
                          key={row.ip}
                          className="cursor-pointer"
                          onClick={() => navigate(`/events?src_ip=${encodeURIComponent(row.ip)}`)}
                        >
                          <TableCell className="font-mono text-xs font-semibold text-cyan-700 dark:text-cyan-300">
                            {row.ip}
                          </TableCell>
                          <TableCell className="font-mono text-xs">
                            {formatNumber(row.count)}
                          </TableCell>
                          <TableCell>
                            <div className="flex flex-wrap gap-1">
                              {row.source_types.map((st) => (
                                <Badge key={st} className="text-[10px]">
                                  {getSourceTypeLabel(st, language)}
                                </Badge>
                              ))}
                            </div>
                          </TableCell>
                          <TableCell>
                            <SeverityBadge severity={row.max_severity} />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                  {t("dashboard.suspiciousUsersTitle")}
                </CardTitle>
                <CardDescription>{t("dashboard.suspiciousUsersDesc")}</CardDescription>
              </CardHeader>
              <CardContent className="p-0">
                {data.suspicious_users.length === 0 ? (
                  <EmptyState title={t("dashboard.suspiciousUsersEmpty")} />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t("dashboard.col.user")}</TableHead>
                        <TableHead>{t("dashboard.col.risk")}</TableHead>
                        <TableHead>{t("dashboard.col.events")}</TableHead>
                        <TableHead>{t("dashboard.col.correlations")}</TableHead>
                        <TableHead>{t("dashboard.col.sources")}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.suspicious_users.map((row) => (
                        <TableRow
                          key={row.username}
                          className="cursor-pointer"
                          onClick={() =>
                            navigate(`/events?username=${encodeURIComponent(row.username)}`)
                          }
                        >
                          <TableCell className="font-mono text-xs font-semibold text-cyan-700 dark:text-cyan-300">
                            {row.username}
                          </TableCell>
                          <TableCell>
                            <RiskScoreBadge score={row.risk_score} />
                          </TableCell>
                          <TableCell className="font-mono text-xs">
                            {formatNumber(row.events)}
                          </TableCell>
                          <TableCell className="font-mono text-xs">
                            {formatNumber(row.correlations)}
                          </TableCell>
                          <TableCell>
                            <div className="flex flex-wrap gap-1">
                              {row.source_types.map((st) => (
                                <Badge key={st} className="text-[10px]">
                                  {getSourceTypeLabel(st, language)}
                                </Badge>
                              ))}
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
