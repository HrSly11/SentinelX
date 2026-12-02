import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, ExternalLink, Network, Play, RotateCcw, Search } from "lucide-react";
import { toast } from "sonner";
import {
  listCorrelationRules,
  listCorrelationRuns,
  listCorrelations,
  runCorrelation,
} from "@/api/correlations";
import { usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import {
  CorrelationStatusBadge,
  RiskScoreBadge,
} from "@/components/common/StatusBadge";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/Dialog";
import { Input, Label } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import {
  Badge,
  Card,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/Surface";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import {
  formatDateTime,
  formatNumber,
  formatShortDateTime,
  toIsoFromLocalInput,
} from "@/lib/format";
import {
  getCorrelationStatusLabel,
  getGroupKeyTypeLabel,
  getRunStatusLabel,
  getRunTriggerLabel,
  getSeverityLabel,
  getSourceTypeLabel,
} from "@/lib/labels";
import {
  CORRELATION_STATUSES,
  GROUP_KEY_TYPES,
  SEVERITIES,
  type CorrelationStatus,
  type GroupKeyType,
  type Severity,
} from "@/types/api";

export function CorrelationsPage() {
  const { language, t } = useI18n();
  const canWrite = usePermission("correlations:write");
  const canReadRules = usePermission("rules:read");
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [runsPage, setRunsPage] = useState(1);

  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [status, setStatus] = useState<CorrelationStatus | "">("");
  const [groupKeyType, setGroupKeyType] = useState<GroupKeyType | "">("");
  const [ruleId, setRuleId] = useState<string>("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const [runModalOpen, setRunModalOpen] = useState(false);
  const [windowMinutes, setWindowMinutes] = useState(15);

  const rulesQuery = useQuery({
    queryKey: ["correlation-rules"],
    queryFn: listCorrelationRules,
    enabled: canReadRules,
  });

  const correlationsQuery = useQuery({
    queryKey: [
      "correlations",
      { page, pageSize, search, severity, status, groupKeyType, ruleId, dateFrom, dateTo },
    ],
    queryFn: () =>
      listCorrelations({
        page,
        page_size: pageSize,
        search: search || undefined,
        severity: severity || undefined,
        status: status || undefined,
        group_key_type: groupKeyType || undefined,
        rule_id: ruleId ? Number(ruleId) : undefined,
        date_from: toIsoFromLocalInput(dateFrom),
        date_to: toIsoFromLocalInput(dateTo),
      }),
  });

  const runsQuery = useQuery({
    queryKey: ["correlation-runs", runsPage],
    queryFn: () => listCorrelationRuns({ page: runsPage, page_size: 15 }),
  });

  const runMutation = useMutation({
    mutationFn: () => runCorrelation(windowMinutes),
    onSuccess: (run) => {
      setRunModalOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["correlations"] });
      void queryClient.invalidateQueries({ queryKey: ["correlation-runs"] });
      void queryClient.invalidateQueries({ queryKey: ["alerts"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(
        `Ejecución completada: ${run.events_scanned} eventos evaluados, ${run.correlations_created} correlaciones nuevas, ${run.alerts_created} alertas.`
      );
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("correlations.title")}
        description={t("correlations.description")}
        actions={
          canWrite ? (
            <Button onClick={() => setRunModalOpen(true)}>
              <Play className="h-4 w-4" />
              {t("correlations.runButton")}
            </Button>
          ) : undefined
        }
      />

      <Tabs defaultValue="correlations">
        <TabsList>
          <TabsTrigger value="correlations">{t("correlations.tab.list")}</TabsTrigger>
          <TabsTrigger value="runs">{t("correlations.tab.runs")}</TabsTrigger>
        </TabsList>

        <TabsContent value="correlations" className="space-y-4">
          <Card className="p-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
                <Input
                  placeholder={t("correlations.searchPlaceholder")}
                  className="pl-9"
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                />
              </div>

              <Select
                aria-label={t("dashboard.severity")}
                value={severity}
                onChange={(e) => {
                  setSeverity(e.target.value as Severity | "");
                  setPage(1);
                }}
              >
                <option value="">{t("common.allSeverities")}</option>
                {SEVERITIES.map((s) => (
                  <option key={s} value={s}>
                    {getSeverityLabel(s, language)}
                  </option>
                ))}
              </Select>

              <Select
                aria-label={t("alerts.col.status")}
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value as CorrelationStatus | "");
                  setPage(1);
                }}
              >
                <option value="">{t("common.allStatuses")}</option>
                {CORRELATION_STATUSES.map((cs) => (
                  <option key={cs} value={cs}>
                    {getCorrelationStatusLabel(cs, language)}
                  </option>
                ))}
              </Select>

              <Select
                aria-label={t("correlations.detail.pivot")}
                value={groupKeyType}
                onChange={(e) => {
                  setGroupKeyType(e.target.value as GroupKeyType | "");
                  setPage(1);
                }}
              >
                <option value="">{t("correlations.anyGroupKey")}</option>
                {GROUP_KEY_TYPES.map((gk) => (
                  <option key={gk} value={gk}>
                    {getGroupKeyTypeLabel(gk, language)}
                  </option>
                ))}
              </Select>

              <Select
                aria-label={t("nav.rules")}
                value={ruleId}
                onChange={(e) => {
                  setRuleId(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">{t("correlations.allRules")}</option>
                {rulesQuery.data?.map((r) => (
                  <option key={r.id} value={String(r.id)}>
                    {r.name}
                  </option>
                ))}
              </Select>
            </div>

            <div className="mt-3 grid gap-3 border-t border-slate-200 pt-3 dark:border-slate-800/70 sm:grid-cols-3">
              <div className="space-y-1">
                <Label>{t("common.from")}</Label>
                <Input
                  type="datetime-local"
                  value={dateFrom}
                  onChange={(e) => {
                    setDateFrom(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
              <div className="space-y-1">
                <Label>{t("common.to")}</Label>
                <Input
                  type="datetime-local"
                  value={dateTo}
                  onChange={(e) => {
                    setDateTo(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
              <div className="flex items-end">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setSearch("");
                    setSeverity("");
                    setStatus("");
                    setGroupKeyType("");
                    setRuleId("");
                    setDateFrom("");
                    setDateTo("");
                    setPage(1);
                  }}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  {t("common.clearFilters")}
                </Button>
              </div>
            </div>
          </Card>

          <Card>
            {correlationsQuery.isLoading ? (
              <TableSkeleton rows={6} />
            ) : correlationsQuery.isError ? (
              <div className="p-4">
                <ErrorState
                  error={correlationsQuery.error}
                  onRetry={() => void correlationsQuery.refetch()}
                />
              </div>
            ) : (correlationsQuery.data?.items ?? []).length === 0 ? (
              <EmptyState
                icon={<Network className="h-5 w-5" />}
                title={t("correlations.emptyTitle")}
                description={t("correlations.emptyDesc")}
              />
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>ID / {t("correlations.detail.window")}</TableHead>
                      <TableHead>{t("nav.rules")}</TableHead>
                      <TableHead>{t("correlations.detail.pivot")}</TableHead>
                      <TableHead>{t("dashboard.col.sources")}</TableHead>
                      <TableHead>{t("dashboard.col.events")}</TableHead>
                      <TableHead>{t("alerts.col.severityRisk")}</TableHead>
                      <TableHead>{t("alerts.col.status")}</TableHead>
                      <TableHead className="text-right">{t("common.detail")}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {correlationsQuery.data?.items.map((corr) => (
                      <TableRow
                        key={corr.id}
                        className="cursor-pointer"
                        onClick={() => navigate(`/correlations/${corr.id}`)}
                      >
                        <TableCell>
                          <div className="font-mono text-xs font-semibold text-cyan-700 dark:text-cyan-300">
                            CORR-{corr.id}
                          </div>
                          <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                            {formatShortDateTime(corr.created_at)}
                          </div>
                        </TableCell>
                        <TableCell className="max-w-xs">
                          <div className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                            {corr.rule_name || t("correlations.detail.multiSource")}
                          </div>
                          <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                            {corr.summary}
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400">
                            {getGroupKeyTypeLabel(corr.group_key_type, language)}
                          </div>
                          <div className="font-mono text-xs font-medium text-cyan-700 dark:text-cyan-300">
                            {corr.group_key_value}
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="flex flex-wrap gap-1">
                            {corr.source_types.map((st) => (
                              <Badge key={st} className="text-[10px]">
                                {getSourceTypeLabel(st, language)}
                              </Badge>
                            ))}
                          </div>
                        </TableCell>
                        <TableCell className="font-mono text-xs">
                          {formatNumber(corr.event_count)}
                        </TableCell>
                        <TableCell>
                          <div className="flex items-center gap-1.5">
                            <RiskScoreBadge score={corr.risk_score} />
                            <SeverityBadge severity={corr.severity} />
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <CorrelationStatusBadge status={corr.status} />
                            {corr.has_ai_analysis && (
                              <Badge className="border-indigo-200 bg-indigo-50 text-[10px] text-indigo-700 dark:border-indigo-800/70 dark:bg-indigo-950/50 dark:text-indigo-300">
                                <Bot className="h-3 w-3" />
                                AI
                              </Badge>
                            )}
                            {corr.alert_id && (
                              <Link
                                to={`/alerts/${corr.alert_id}`}
                                onClick={(e) => e.stopPropagation()}
                                className="rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 font-mono text-[10px] text-amber-800 hover:underline dark:border-amber-800/70 dark:bg-amber-950/50 dark:text-amber-300"
                              >
                                ALR-{corr.alert_id}
                              </Link>
                            )}
                          </div>
                        </TableCell>
                        <TableCell className="text-right">
                          <Button variant="ghost" size="sm">
                            {t("correlations.viewMap")}
                            <ExternalLink className="h-3.5 w-3.5" />
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <Pagination
                  page={correlationsQuery.data?.page ?? page}
                  pageSize={correlationsQuery.data?.page_size ?? pageSize}
                  total={correlationsQuery.data?.total ?? 0}
                  pages={correlationsQuery.data?.pages ?? 1}
                  onPageChange={setPage}
                  onPageSizeChange={(sz) => {
                    setPageSize(sz);
                    setPage(1);
                  }}
                />
              </>
            )}
          </Card>
        </TabsContent>

        <TabsContent value="runs">
          <Card>
            {runsQuery.isLoading ? (
              <TableSkeleton rows={5} />
            ) : runsQuery.isError ? (
              <div className="p-4">
                <ErrorState error={runsQuery.error} onRetry={() => void runsQuery.refetch()} />
              </div>
            ) : (runsQuery.data?.items ?? []).length === 0 ? (
              <EmptyState title="Aún no se registran ejecuciones del motor de correlación" />
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Ejecución</TableHead>
                      <TableHead>Disparador</TableHead>
                      <TableHead>Ventana evaluada</TableHead>
                      <TableHead>Eventos / Grupos</TableHead>
                      <TableHead>Correlaciones (nuevas / act.)</TableHead>
                      <TableHead>Alertas</TableHead>
                      <TableHead>Estado</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {runsQuery.data?.items.map((run) => (
                      <TableRow key={run.id}>
                        <TableCell>
                          <div className="font-mono text-xs font-semibold text-slate-200">
                            RUN-{run.id}
                          </div>
                          <div className="text-[11px] text-slate-400">
                            {formatDateTime(run.started_at)}
                          </div>
                        </TableCell>
                        <TableCell>
                          <Badge>{getRunTriggerLabel(run.trigger, language)}</Badge>
                        </TableCell>
                        <TableCell className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                          {formatShortDateTime(run.window_start)} →{" "}
                          {formatShortDateTime(run.window_end)}
                        </TableCell>
                        <TableCell className="font-mono text-xs">
                          {formatNumber(run.events_scanned)} / {formatNumber(run.groups_evaluated)}
                        </TableCell>
                        <TableCell className="font-mono text-xs">
                          <span className="text-cyan-700 dark:text-cyan-300">
                            +{run.correlations_created}
                          </span>{" "}
                          / {run.correlations_updated}
                        </TableCell>
                        <TableCell className="font-mono text-xs text-amber-700 dark:text-amber-300">
                          {run.alerts_created}
                        </TableCell>
                        <TableCell>
                          <Badge
                            className={
                              run.status === "success"
                                ? "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                                : run.status === "failed"
                                  ? "border-rose-300 bg-rose-50 text-rose-700 dark:border-rose-800/70 dark:bg-rose-950/60 dark:text-rose-300"
                                  : "border-cyan-300 bg-cyan-50 text-cyan-800 dark:border-cyan-800/70 dark:bg-cyan-950/60 dark:text-cyan-300"
                            }
                          >
                            {getRunStatusLabel(run.status, language)}
                          </Badge>
                          {run.error && (
                            <p className="mt-1 max-w-xs truncate text-[11px] text-rose-400">
                              {run.error}
                            </p>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <Pagination
                  page={runsQuery.data?.page ?? runsPage}
                  pageSize={runsQuery.data?.page_size ?? 15}
                  total={runsQuery.data?.total ?? 0}
                  pages={runsQuery.data?.pages ?? 1}
                  onPageChange={setRunsPage}
                />
              </>
            )}
          </Card>
        </TabsContent>
      </Tabs>

      {/* Manual Run Modal */}
      <Dialog open={runModalOpen} onOpenChange={setRunModalOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Ejecutar motor de correlación multi-fuente</DialogTitle>
            <DialogDescription>
              Agrupará los eventos no duplicados de la ventana indicada, evaluará las reglas activas
              y generará narrativa contextual.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-2">
            <Label htmlFor="corr-window">Ventana retrospectiva (minutos)</Label>
            <Input
              id="corr-window"
              type="number"
              min={5}
              max={1440}
              value={windowMinutes}
              onChange={(e) => setWindowMinutes(Math.max(5, Number(e.target.value) || 15))}
            />
            <p className="text-[11px] text-slate-400">
              Valor estándar del Caso 03: 15 minutos. Amplíe a 60–120 minutos si inyectó eventos
              históricos.
            </p>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setRunModalOpen(false)}>
              Cancelar
            </Button>
            <Button onClick={() => runMutation.mutate()} isLoading={runMutation.isPending}>
              <Play className="h-4 w-4" />
              Iniciar evaluación
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
