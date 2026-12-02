import { useQuery } from "@tanstack/react-query";
import { Activity, CheckCircle2, Clock, ExternalLink, Gauge, RefreshCw, Server, ShieldAlert } from "lucide-react";
import { getHealth, getJMeterSummary, listServicesHealth } from "@/api/platform";
import { PageHeader } from "@/components/common/PageHeader";
import { ServiceStatusBadge } from "@/components/common/StatusBadge";
import { ErrorState } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Skeleton,
} from "@/components/ui/Surface";
import { useI18n } from "@/i18n/I18nContext";
import { formatDateTime, formatNumber } from "@/lib/format";
import { getServiceNameLabel } from "@/lib/labels";

export function HealthPage() {
  const { language, t } = useI18n();
  const apiHealthQuery = useQuery({
    queryKey: ["health", "ping"],
    queryFn: getHealth,
  });

  const servicesQuery = useQuery({
    queryKey: ["health", "services"],
    queryFn: listServicesHealth,
    refetchInterval: 30_000,
  });

  const jmeterQuery = useQuery({
    queryKey: ["health", "jmeter"],
    queryFn: getJMeterSummary,
  });

  const handleRefresh = () => {
    void apiHealthQuery.refetch();
    void servicesQuery.refetch();
    void jmeterQuery.refetch();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("health.title")}
        description={t("health.description")}
        badge={
          apiHealthQuery.data && (
            <Badge className="font-mono text-xs text-cyan-700 dark:text-cyan-300">
              Backend v{apiHealthQuery.data.version}
            </Badge>
          )
        }
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={handleRefresh}
            isLoading={servicesQuery.isFetching}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            {t("health.checkServices")}
          </Button>
        }
      />

      {servicesQuery.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <Skeleton key={idx} className="h-40 w-full" />
          ))}
        </div>
      ) : servicesQuery.isError ? (
        <ErrorState error={servicesQuery.error} onRetry={handleRefresh} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {servicesQuery.data?.map((svc) => (
            <Card key={svc.name}>
              <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-cyan-600 dark:border-slate-800 dark:bg-slate-950 dark:text-cyan-400">
                    <Server className="h-4 w-4" />
                  </div>
                  <div>
                    <CardTitle>{getServiceNameLabel(svc.name, language)}</CardTitle>
                    <CardDescription className="font-mono text-[11px]">{svc.name}</CardDescription>
                  </div>
                </div>
                <ServiceStatusBadge status={svc.status} />
              </CardHeader>
              <CardContent className="space-y-3 pt-2 text-xs">
                <p className="min-h-[36px] text-slate-700 dark:text-slate-300">{svc.detail}</p>
                <div className="flex items-center justify-between border-t border-slate-200 pt-2.5 text-[11px] text-slate-500 dark:border-slate-800/80 dark:text-slate-400">
                  <span className="flex items-center gap-1 font-mono">
                    <Activity className="h-3 w-3 text-cyan-600 dark:text-cyan-400" />
                    {svc.latency_ms !== null
                      ? `${Math.round(svc.latency_ms)} ms`
                      : t("health.noLatency")}
                  </span>
                  <span className="flex items-center gap-1 font-mono">
                    <Clock className="h-3 w-3" />
                    {formatDateTime(svc.checked_at)}
                  </span>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Apache JMeter Performance & Load Testing Panel */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-cyan-500/30 bg-cyan-50 text-cyan-700 dark:bg-cyan-500/10 dark:text-cyan-400">
              <Gauge className="h-5 w-5" />
            </div>
            <div>
              <CardTitle className="flex items-center gap-2">
                {t("health.jmeterTitle")}
                {jmeterQuery.data?.available && (
                  <Badge
                    className={
                      jmeterQuery.data.sla_passed
                        ? "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-500/40 dark:bg-emerald-500/15 dark:text-emerald-300"
                        : "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-500/40 dark:bg-amber-500/15 dark:text-amber-300"
                    }
                  >
                    {jmeterQuery.data.sla_passed ? (
                      <span className="inline-flex items-center gap-1">
                        <CheckCircle2 className="h-3 w-3" /> {t("health.slaPassed")}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1">
                        <ShieldAlert className="h-3 w-3" /> {t("health.slaReview")}
                      </span>
                    )}
                  </Badge>
                )}
              </CardTitle>
              <CardDescription>{t("health.jmeterDesc")}</CardDescription>
            </div>
          </div>

          {jmeterQuery.data?.available && (
            <a
              href={jmeterQuery.data.report_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-md border border-cyan-300 bg-cyan-50 px-3 py-1.5 text-xs font-medium text-cyan-800 transition hover:bg-cyan-100 dark:border-cyan-500/40 dark:bg-cyan-500/15 dark:text-cyan-200 dark:hover:bg-cyan-500/25"
            >
              {t("health.openJmeter")}
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </CardHeader>

        <CardContent className="space-y-4">
          {jmeterQuery.isLoading ? (
            <Skeleton className="h-32 w-full" />
          ) : jmeterQuery.isError ? (
            <p className="text-xs text-rose-600 dark:text-rose-400">
              No se pudo consultar el resumen de rendimiento de Apache JMeter en el backend.
            </p>
          ) : !jmeterQuery.data?.available ? (
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Aún no se ha ejecutado una corrida de carga. Ejecute{" "}
              <code className="rounded bg-slate-100 px-1.5 py-0.5 text-cyan-700 dark:bg-slate-900 dark:text-cyan-300">
                infra\scripts\run-jmeter.ps1 -Mode run
              </code>{" "}
              para generar las métricas y el Dashboard HTML de Apache JMeter.
            </p>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {t("health.totalSamples")}
                  </p>
                  <p className="mt-1 font-mono text-lg font-semibold text-slate-900 dark:text-slate-100">
                    {formatNumber(jmeterQuery.data.total_samples)}
                  </p>
                  <p className="text-[11px] text-slate-500">{jmeterQuery.data.duration_sec} s</p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {t("health.errorRate")}
                  </p>
                  <p
                    className={`mt-1 font-mono text-lg font-semibold ${
                      jmeterQuery.data.error_rate_pct === 0
                        ? "text-emerald-600 dark:text-emerald-400"
                        : "text-rose-600 dark:text-rose-400"
                    }`}
                  >
                    {jmeterQuery.data.error_rate_pct.toFixed(2)}%
                  </p>
                  <p className="text-[11px] text-slate-500">{jmeterQuery.data.error_count}</p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {t("health.throughput")}
                  </p>
                  <p className="mt-1 font-mono text-lg font-semibold text-cyan-700 dark:text-cyan-300">
                    {jmeterQuery.data.throughput_rps} req/s
                  </p>
                  <p className="text-[11px] text-slate-500">
                    {jmeterQuery.data.received_kb_per_sec} KB/s
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {t("health.avgLatency")}
                  </p>
                  <p className="mt-1 font-mono text-lg font-semibold text-slate-900 dark:text-slate-100">
                    {jmeterQuery.data.avg_ms} ms
                  </p>
                  <p className="text-[11px] text-slate-500">p50: {jmeterQuery.data.median_ms} ms</p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {t("health.p95p99")}
                  </p>
                  <p className="mt-1 font-mono text-lg font-semibold text-slate-900 dark:text-slate-100">
                    {jmeterQuery.data.p95_ms} / {jmeterQuery.data.p99_ms} ms
                  </p>
                  <p className="text-[11px] text-slate-500">P90: {jmeterQuery.data.p90_ms} ms</p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/60">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {t("health.apdex")}
                  </p>
                  <p className="mt-1 font-mono text-lg font-semibold text-emerald-700 dark:text-emerald-300">
                    {jmeterQuery.data.apdex.toFixed(3)}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    {jmeterQuery.data.executed_at ? formatDateTime(jmeterQuery.data.executed_at) : "—"}
                  </p>
                </div>
              </div>

              {jmeterQuery.data.endpoints.length > 0 && (
                <div className="overflow-x-auto rounded-lg border border-slate-800">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase text-slate-400">
                      <tr>
                        <th className="px-3 py-2">Transacción / Endpoint</th>
                        <th className="px-3 py-2 text-right">Muestras</th>
                        <th className="px-3 py-2 text-right">Error %</th>
                        <th className="px-3 py-2 text-right">Media (ms)</th>
                        <th className="px-3 py-2 text-right">P90 (ms)</th>
                        <th className="px-3 py-2 text-right">P95 (ms)</th>
                        <th className="px-3 py-2 text-right">P99 (ms)</th>
                        <th className="px-3 py-2 text-right">Req/s</th>
                        <th className="px-3 py-2 text-right">APDEX</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {jmeterQuery.data.endpoints.map((ep) => (
                        <tr key={ep.label} className="hover:bg-slate-900/50">
                          <td className="px-3 py-2 font-mono text-[11px] text-slate-200">{ep.label}</td>
                          <td className="px-3 py-2 text-right font-mono text-slate-300">{ep.samples}</td>
                          <td
                            className={`px-3 py-2 text-right font-mono ${
                              ep.error_rate_pct === 0 ? "text-emerald-400" : "text-rose-400"
                            }`}
                          >
                            {ep.error_rate_pct.toFixed(2)}%
                          </td>
                          <td className="px-3 py-2 text-right font-mono text-slate-300">{ep.avg_ms}</td>
                          <td className="px-3 py-2 text-right font-mono text-slate-300">{ep.p90_ms}</td>
                          <td className="px-3 py-2 text-right font-mono text-slate-200">{ep.p95_ms}</td>
                          <td className="px-3 py-2 text-right font-mono text-slate-200">{ep.p99_ms}</td>
                          <td className="px-3 py-2 text-right font-mono text-cyan-300">{ep.throughput_rps}</td>
                          <td className="px-3 py-2 text-right font-mono text-emerald-300">{ep.apdex.toFixed(3)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
