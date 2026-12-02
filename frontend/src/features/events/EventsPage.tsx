import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  CopyCheck,
  Eye,
  Filter,
  FlaskConical,
  GitCommitHorizontal,
  Network,
  Radio,
  RotateCcw,
  Search,
  ShieldAlert,
  Upload,
} from "lucide-react";
import { toast } from "sonner";
import { getEvent, getEventStats, ingestEvents, listEvents, simulateEvents } from "@/api/events";
import { listSources } from "@/api/sources";
import { usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { RiskScoreBadge } from "@/components/common/StatusBadge";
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
  Skeleton,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/Surface";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { Textarea } from "@/components/ui/Textarea";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import {
  formatDateTime,
  formatNumber,
  formatShortDateTime,
  toIsoFromLocalInput,
} from "@/lib/format";
import {
  getEventTypeLabel,
  getGroupKeyTypeLabel,
  getSeverityLabel,
  getSimulationScenarioMeta,
  getSourceTypeLabel,
  getTraceStageLabel,
} from "@/lib/labels";
import {
  EVENT_TYPES,
  SEVERITIES,
  SIMULATION_SCENARIOS,
  SOURCE_TYPES,
  type EventSort,
  type Severity,
  type SimulationScenario,
  type SourceType,
} from "@/types/api";

export function EventsPage() {
  const { language, t } = useI18n();
  const canWrite = usePermission("events:write");
  const canReadSources = usePermission("sources:read");
  const navigate = useNavigate();
  const params = useParams<{ id?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState(searchParams.get("search") ?? "");
  const [sourceId, setSourceId] = useState<string>(searchParams.get("source_id") ?? "");
  const [sourceType, setSourceType] = useState<SourceType | "">(
    (searchParams.get("source_type") as SourceType) ?? ""
  );
  const [eventType, setEventType] = useState<string>(searchParams.get("event_type") ?? "");
  const [severity, setSeverity] = useState<Severity | "">(
    (searchParams.get("severity") as Severity) ?? ""
  );
  const [srcIp, setSrcIp] = useState(searchParams.get("src_ip") ?? "");
  const [username, setUsername] = useState(searchParams.get("username") ?? "");
  const [hostname, setHostname] = useState(searchParams.get("hostname") ?? "");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [duplicateFilter, setDuplicateFilter] = useState<"" | "true" | "false">("");
  const [correlatedFilter, setCorrelatedFilter] = useState<"" | "true" | "false">("");
  const [sort, setSort] = useState<EventSort>("-occurred_at");
  const [showAdvancedFilters, setShowAdvancedFilters] = useState(
    Boolean(searchParams.get("src_ip") || searchParams.get("username"))
  );

  // Selected event inspector
  const [selectedEventId, setSelectedEventId] = useState<number | null>(
    params.id ? Number(params.id) : null
  );

  useEffect(() => {
    if (params.id) {
      const parsed = Number(params.id);
      if (!Number.isNaN(parsed)) setSelectedEventId(parsed);
    }
  }, [params.id]);

  useEffect(() => {
    const qSearch = searchParams.get("search") ?? "";
    const qSourceId = searchParams.get("source_id") ?? "";
    const qSourceType = (searchParams.get("source_type") as SourceType) ?? "";
    const qEventType = searchParams.get("event_type") ?? "";
    const qSeverity = (searchParams.get("severity") as Severity) ?? "";
    const qSrcIp = searchParams.get("src_ip") ?? "";
    const qUsername = searchParams.get("username") ?? "";
    const qHostname = searchParams.get("hostname") ?? "";
    if (qSearch) setSearch(qSearch);
    if (qSourceId) setSourceId(qSourceId);
    if (qSourceType) setSourceType(qSourceType);
    if (qEventType) setEventType(qEventType);
    if (qSeverity) setSeverity(qSeverity);
    if (qSrcIp) {
      setSrcIp(qSrcIp);
      setShowAdvancedFilters(true);
    }
    if (qUsername) {
      setUsername(qUsername);
      setShowAdvancedFilters(true);
    }
    if (qHostname) {
      setHostname(qHostname);
      setShowAdvancedFilters(true);
    }
  }, [searchParams]);

  // Simulator modal state
  const [simOpen, setSimOpen] = useState(false);
  const [scenario, setScenario] = useState<SimulationScenario>("campaign");
  const [minutesAgo, setMinutesAgo] = useState(5);

  // Manual ingest modal state
  const [manualOpen, setManualOpen] = useState(false);
  const [manualSourceId, setManualSourceId] = useState<string>("");
  const [manualJson, setManualJson] = useState(
    '[\n  {\n    "event_type": "auth_failure",\n    "src_ip": "198.51.100.42",\n    "username": "jperez",\n    "severity": "medium",\n    "message": "Intento fallido de autenticación manual"\n  }\n]'
  );

  const sourcesQuery = useQuery({
    queryKey: ["sources", "options"],
    queryFn: () => listSources({ page: 1, page_size: 100 }),
    enabled: canReadSources,
  });

  const statsQuery = useQuery({
    queryKey: ["events", "stats", { dateFrom, dateTo }],
    queryFn: () =>
      getEventStats({
        date_from: toIsoFromLocalInput(dateFrom),
        date_to: toIsoFromLocalInput(dateTo),
      }),
  });

  const eventsQuery = useQuery({
    queryKey: [
      "events",
      {
        page,
        pageSize,
        search,
        sourceId,
        sourceType,
        eventType,
        severity,
        srcIp,
        username,
        hostname,
        dateFrom,
        dateTo,
        duplicateFilter,
        correlatedFilter,
        sort,
      },
    ],
    queryFn: () =>
      listEvents({
        page,
        page_size: pageSize,
        search: search || undefined,
        source_id: sourceId ? Number(sourceId) : undefined,
        source_type: sourceType || undefined,
        event_type: eventType || undefined,
        severity: severity || undefined,
        src_ip: srcIp || undefined,
        username: username || undefined,
        hostname: hostname || undefined,
        date_from: toIsoFromLocalInput(dateFrom),
        date_to: toIsoFromLocalInput(dateTo),
        is_duplicate: duplicateFilter === "" ? undefined : duplicateFilter === "true",
        correlated: correlatedFilter === "" ? undefined : correlatedFilter === "true",
        sort,
      }),
  });

  const detailQuery = useQuery({
    queryKey: ["events", "detail", selectedEventId],
    queryFn: () => getEvent(selectedEventId!),
    enabled: selectedEventId !== null,
  });

  const simulateMutation = useMutation({
    mutationFn: () => simulateEvents({ scenario, minutes_ago: minutesAgo }),
    onSuccess: (res) => {
      setSimOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["events"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success(
        `Escenario DEMO inyectado: ${res.accepted} aceptados, ${res.duplicates} duplicados, ${res.rejected} rechazados.`
      );
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const manualIngestMutation = useMutation({
    mutationFn: async () => {
      const sid = Number(manualSourceId);
      if (!sid) throw new Error("Seleccione una fuente destino.");
      let parsed: unknown;
      try {
        parsed = JSON.parse(manualJson);
      } catch {
        throw new Error("El cuerpo JSON ingresado no es válido.");
      }
      const eventsArray = Array.isArray(parsed) ? parsed : [parsed];
      return ingestEvents({
        source_id: sid,
        events: eventsArray as Record<string, unknown>[],
      });
    },
    onSuccess: (res) => {
      setManualOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["events"] });
      toast.success(
        `Ingesta procesada: ${res.accepted} aceptados, ${res.duplicates} duplicados.`
      );
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const resetFilters = () => {
    setSearch("");
    setSourceId("");
    setSourceType("");
    setEventType("");
    setSeverity("");
    setSrcIp("");
    setUsername("");
    setHostname("");
    setDateFrom("");
    setDateTo("");
    setDuplicateFilter("");
    setCorrelatedFilter("");
    setSort("-occurred_at");
    setPage(1);
    setSearchParams({});
  };

  const closeDetail = () => {
    setSelectedEventId(null);
    if (params.id) {
      navigate("/events", { replace: true });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("events.title")}
        description={t("events.description")}
        actions={
          canWrite ? (
            <>
              <Button variant="outline" onClick={() => setManualOpen(true)}>
                <Upload className="h-4 w-4" />
                {t("events.manualIngest")}
              </Button>
              <Button onClick={() => setSimOpen(true)}>
                <FlaskConical className="h-4 w-4" />
                {t("events.simulateDemo")}
              </Button>
            </>
          ) : undefined
        }
      />

      {/* Primary & Advanced Filter Bar */}
      {statsQuery.data && statsQuery.data.by_source_type.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="font-mono text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {t("events.summaryBySource")}
          </span>
          {statsQuery.data.by_source_type.map((b) => (
            <Badge key={b.key} className="font-mono text-[11px]">
              {getSourceTypeLabel(b.key, language)}: {formatNumber(b.count)}
            </Badge>
          ))}
        </div>
      )}
      <Card className="p-4 space-y-3">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
            <Input
              placeholder={t("events.searchPlaceholder")}
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <Select
            aria-label={t("dashboard.sourceType")}
            value={sourceType}
            onChange={(e) => {
              setSourceType(e.target.value as SourceType | "");
              setPage(1);
            }}
          >
            <option value="">{t("events.allSourceTypes")}</option>
            {SOURCE_TYPES.map((st) => (
              <option key={st} value={st}>
                {getSourceTypeLabel(st, language)}
              </option>
            ))}
          </Select>

          <Select
            aria-label={t("dashboard.severity")}
            value={severity}
            onChange={(e) => {
              setSeverity(e.target.value as Severity | "");
              setPage(1);
            }}
          >
            <option value="">{t("common.allSeverities")}</option>
            {SEVERITIES.map((sev) => (
              <option key={sev} value={sev}>
                {getSeverityLabel(sev, language)}
              </option>
            ))}
          </Select>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant={showAdvancedFilters ? "secondary" : "outline"}
              className="flex-1"
              onClick={() => setShowAdvancedFilters((prev) => !prev)}
            >
              <Filter className="h-3.5 w-3.5" />
              {t("events.advancedFilters")}
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              title={t("common.resetFilters")}
              onClick={resetFilters}
            >
              <RotateCcw className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {showAdvancedFilters && (
          <div className="grid gap-3 border-t border-slate-800/80 pt-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <Label>Fuente específica</Label>
              <Select
                value={sourceId}
                onChange={(e) => {
                  setSourceId(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">Cualquier conector</option>
                {sourcesQuery.data?.items.map((s) => (
                  <option key={s.id} value={String(s.id)}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1">
              <Label>Tipo de evento normalizado</Label>
              <Select
                value={eventType}
                onChange={(e) => {
                  setEventType(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">Todos los tipos de evento</option>
                {EVENT_TYPES.map((et) => (
                  <option key={et} value={et}>
                    {getEventTypeLabel(et, language)}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1">
              <Label>IP de origen</Label>
              <Input
                placeholder="ej. 185.220.101.4"
                className="font-mono text-xs"
                value={srcIp}
                onChange={(e) => {
                  setSrcIp(e.target.value);
                  setPage(1);
                }}
              />
            </div>

            <div className="space-y-1">
              <Label>Usuario</Label>
              <Input
                placeholder="ej. jperez"
                className="font-mono text-xs"
                value={username}
                onChange={(e) => {
                  setUsername(e.target.value);
                  setPage(1);
                }}
              />
            </div>

            <div className="space-y-1">
              <Label>Equipo (hostname)</Label>
              <Input
                placeholder="ej. WKSTN-FIN-01"
                className="font-mono text-xs"
                value={hostname}
                onChange={(e) => {
                  setHostname(e.target.value);
                  setPage(1);
                }}
              />
            </div>

            <div className="space-y-1">
              <Label>Desde</Label>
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
              <Label>Hasta</Label>
              <Input
                type="datetime-local"
                value={dateTo}
                onChange={(e) => {
                  setDateTo(e.target.value);
                  setPage(1);
                }}
              />
            </div>

            <div className="space-y-1">
              <Label>Ordenamiento</Label>
              <Select
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value as EventSort);
                  setPage(1);
                }}
              >
                <option value="-occurred_at">Más recientes primero</option>
                <option value="occurred_at">Más antiguos primero</option>
                <option value="severity">Mayor severidad</option>
              </Select>
            </div>

            <div className="space-y-1">
              <Label>Estado de correlación</Label>
              <Select
                value={correlatedFilter}
                onChange={(e) => {
                  setCorrelatedFilter(e.target.value as "" | "true" | "false");
                  setPage(1);
                }}
              >
                <option value="">Todos</option>
                <option value="true">Solo correlacionados</option>
                <option value="false">No correlacionados</option>
              </Select>
            </div>

            <div className="space-y-1">
              <Label>Deduplicación</Label>
              <Select
                value={duplicateFilter}
                onChange={(e) => {
                  setDuplicateFilter(e.target.value as "" | "true" | "false");
                  setPage(1);
                }}
              >
                <option value="">Incluir todos</option>
                <option value="false">Ocultar duplicados</option>
                <option value="true">Solo duplicados</option>
              </Select>
            </div>
          </div>
        )}
      </Card>

      {/* Events Table */}
      <Card>
        {eventsQuery.isLoading ? (
          <TableSkeleton rows={8} />
        ) : eventsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={eventsQuery.error} onRetry={() => void eventsQuery.refetch()} />
          </div>
        ) : (eventsQuery.data?.items ?? []).length === 0 ? (
          <EmptyState
            icon={<Radio className="h-5 w-5" />}
            title={t("events.emptyTitle")}
            description={t("events.emptyDesc")}
          />
        ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("events.col.idDate")}</TableHead>
                  <TableHead>{t("events.col.source")}</TableHead>
                  <TableHead>{t("events.col.eventType")}</TableHead>
                  <TableHead>{t("events.col.severity")}</TableHead>
                  <TableHead>{t("events.col.entities")}</TableHead>
                  <TableHead>{t("events.col.message")}</TableHead>
                  <TableHead>{t("events.col.indicators")}</TableHead>
                  <TableHead className="text-right">{t("common.detail")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {eventsQuery.data?.items.map((ev) => (
                  <TableRow
                    key={ev.id}
                    className="cursor-pointer"
                    onClick={() => setSelectedEventId(ev.id)}
                  >
                    <TableCell>
                      <div className="font-mono text-xs font-semibold text-cyan-700 dark:text-cyan-300">
                        EVT-{ev.id}
                      </div>
                      <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        {formatShortDateTime(ev.occurred_at)}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="text-xs font-medium text-slate-800 dark:text-slate-200">
                        {ev.source_name}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {getSourceTypeLabel(ev.source_type, language)}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="text-xs font-medium text-slate-800 dark:text-slate-200">
                        {getEventTypeLabel(ev.event_type, language)}
                      </div>
                      <div className="font-mono text-[10px] text-slate-500">{ev.event_type}</div>
                    </TableCell>
                    <TableCell>
                      <SeverityBadge severity={ev.severity} />
                    </TableCell>
                    <TableCell className="font-mono text-xs">
                      <div className="text-slate-800 dark:text-slate-200">{ev.src_ip || "—"}</div>
                      <div className="text-[11px] text-slate-500 dark:text-slate-400">
                        {[ev.username, ev.hostname].filter(Boolean).join(" @ ") || "—"}
                      </div>
                    </TableCell>
                    <TableCell className="max-w-xs truncate text-xs text-slate-700 dark:text-slate-300">
                      {ev.message}
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-1">
                        {ev.correlated && (
                          <Badge className="border-cyan-200 bg-cyan-50 text-[10px] text-cyan-800 dark:border-cyan-800/70 dark:bg-cyan-950/60 dark:text-cyan-300">
                            {t("events.badge.correlated")}
                          </Badge>
                        )}
                        {ev.ioc_match && (
                          <Badge className="border-rose-200 bg-rose-50 text-[10px] text-rose-700 dark:border-rose-800/70 dark:bg-rose-950/60 dark:text-rose-300">
                            IoC
                          </Badge>
                        )}
                        {ev.is_duplicate && (
                          <Badge className="border-amber-200 bg-amber-50 text-[10px] text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/50 dark:text-amber-300">
                            {t("events.badge.duplicate")}
                          </Badge>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedEventId(ev.id);
                        }}
                      >
                        <Eye className="h-3.5 w-3.5" />
                        {t("common.inspect")}
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>

            <Pagination
              page={eventsQuery.data?.page ?? page}
              pageSize={eventsQuery.data?.page_size ?? pageSize}
              total={eventsQuery.data?.total ?? 0}
              pages={eventsQuery.data?.pages ?? 1}
              onPageChange={setPage}
              onPageSizeChange={(sz) => {
                setPageSize(sz);
                setPage(1);
              }}
            />
          </>
        )}
      </Card>

      {/* Event Detail Inspector Dialog */}
      <Dialog open={selectedEventId !== null} onOpenChange={(open) => !open && closeDetail()}>
        <DialogContent className="max-w-4xl">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 font-mono">
              Inspector de evento EVT-{selectedEventId}
              {detailQuery.data && <SeverityBadge severity={detailQuery.data.severity} />}
            </DialogTitle>
            <DialogDescription>
              Esquema normalizado, huella criptográfica, trazabilidad de procesamiento y carga cruda.
            </DialogDescription>
          </DialogHeader>

          {detailQuery.isLoading ? (
            <div className="space-y-3 py-4">
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-48 w-full" />
            </div>
          ) : detailQuery.isError || !detailQuery.data ? (
            <ErrorState error={detailQuery.error} onRetry={() => void detailQuery.refetch()} />
          ) : (
            <div className="space-y-5">
              {detailQuery.data.is_duplicate && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-800/70 bg-amber-950/35 px-4 py-2.5 text-xs text-amber-200">
                  <span className="flex items-center gap-2">
                    <CopyCheck className="h-4 w-4 text-amber-400" />
                    Evento marcado como duplicado dentro de la ventana de 24 h (excluido de correlación).
                  </span>
                  {detailQuery.data.duplicate_of_id && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setSelectedEventId(detailQuery.data.duplicate_of_id!)}
                    >
                      Ver evento original EVT-{detailQuery.data.duplicate_of_id}
                    </Button>
                  )}
                </div>
              )}

              {detailQuery.data.ioc_match && (
                <div className="flex items-center gap-2 rounded-lg border border-rose-800/70 bg-rose-950/40 px-4 py-2.5 text-xs text-rose-200">
                  <ShieldAlert className="h-4 w-4 text-rose-400" />
                  Coincidencia positiva con el catálogo activo de Indicadores de Compromiso (IoC).
                </div>
              )}

              {/* Key-value summary grid */}
              <div className="grid gap-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-xs sm:grid-cols-3">
                <div>
                  <span className="text-slate-500">Fuente:</span>
                  <p className="font-medium text-slate-200">
                    {detailQuery.data.source_name} ({getSourceTypeLabel(detailQuery.data.source_type)})
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Tipo de evento:</span>
                  <p className="font-medium text-slate-200">
                    {getEventTypeLabel(detailQuery.data.event_type)}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Canal de ingesta:</span>
                  <p className="font-mono text-slate-200">{detailQuery.data.ingest_channel}</p>
                </div>
                <div>
                  <span className="text-slate-500">Ocurrido en origen:</span>
                  <p className="font-mono text-slate-200">
                    {formatDateTime(detailQuery.data.occurred_at)}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Recibido en SIEM:</span>
                  <p className="font-mono text-slate-200">
                    {formatDateTime(detailQuery.data.received_at)}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Acción / Resultado:</span>
                  <p className="font-mono text-slate-200">
                    {detailQuery.data.action || "—"} / {detailQuery.data.outcome || "—"}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Origen (IP:puerto):</span>
                  <p className="font-mono text-cyan-300">
                    {detailQuery.data.src_ip || "—"}
                    {detailQuery.data.src_port ? `:${detailQuery.data.src_port}` : ""}
                    {detailQuery.data.country ? ` (${detailQuery.data.country})` : ""}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Destino (IP:puerto):</span>
                  <p className="font-mono text-slate-200">
                    {detailQuery.data.dst_ip || "—"}
                    {detailQuery.data.dst_port ? `:${detailQuery.data.dst_port}` : ""}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Usuario / Hostname:</span>
                  <p className="font-mono text-slate-200">
                    {detailQuery.data.username || "—"} @ {detailQuery.data.hostname || "—"}
                  </p>
                </div>
                <div className="sm:col-span-3">
                  <span className="text-slate-500">Mensaje normalizado:</span>
                  <p className="mt-0.5 text-slate-100">{detailQuery.data.message}</p>
                </div>
                <div className="sm:col-span-3">
                  <span className="text-slate-500">Huella SHA-256 (fingerprint):</span>
                  <p className="mt-0.5 break-all font-mono text-[11px] text-slate-400">
                    {detailQuery.data.fingerprint}
                  </p>
                </div>
              </div>

              <Tabs defaultValue="trace">
                <TabsList>
                  <TabsTrigger value="trace">
                    Trazabilidad ({detailQuery.data.trace.length})
                  </TabsTrigger>
                  <TabsTrigger value="correlations">
                    Correlaciones ({detailQuery.data.correlations.length})
                  </TabsTrigger>
                  <TabsTrigger value="normalized">JSON normalizado</TabsTrigger>
                  <TabsTrigger value="raw">JSON crudo (raw)</TabsTrigger>
                </TabsList>

                <TabsContent value="trace">
                  <div className="space-y-2 rounded-lg border border-slate-800 bg-slate-950/60 p-4">
                    {detailQuery.data.trace.length === 0 ? (
                      <p className="text-xs text-slate-400">Sin etapas registradas.</p>
                    ) : (
                      detailQuery.data.trace.map((step, idx) => (
                        <div
                          key={idx}
                          className="flex items-start gap-3 border-l-2 border-cyan-600/60 pl-3 py-1"
                        >
                          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
                          <div className="min-w-0 flex-1 text-xs">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold text-slate-900 dark:text-slate-100">
                                {getTraceStageLabel(step.stage, language)}
                              </span>
                              <span className="font-mono text-[11px] text-slate-400">
                                {formatDateTime(step.at)}
                              </span>
                            </div>
                            <p className="mt-0.5 text-slate-400">{step.detail}</p>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </TabsContent>

                <TabsContent value="correlations">
                  {detailQuery.data.correlations.length === 0 ? (
                    <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-6 text-center text-xs text-slate-400">
                      Este evento aún no forma parte de ninguna correlación multi-fuente.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {detailQuery.data.correlations.map((corr) => (
                        <Link
                          key={corr.id}
                          to={`/correlations/${corr.id}`}
                          onClick={closeDetail}
                          className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs transition hover:border-cyan-600/60"
                        >
                          <div className="flex items-center gap-3">
                            <Network className="h-4 w-4 text-cyan-400" />
                            <div>
                              <span className="font-mono font-semibold text-cyan-300">
                                CORR-{corr.id}
                              </span>{" "}
                              · {getGroupKeyTypeLabel(corr.group_key_type, language)}:{" "}
                              <span className="font-mono text-slate-200">
                                {corr.group_key_value}
                              </span>
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <RiskScoreBadge score={corr.risk_score} />
                            <SeverityBadge severity={corr.severity} />
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}
                </TabsContent>

                <TabsContent value="normalized">
                  <pre className="max-h-72 overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-slate-300">
                    {JSON.stringify(detailQuery.data.normalized, null, 2)}
                  </pre>
                </TabsContent>

                <TabsContent value="raw">
                  <pre className="max-h-72 overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-slate-300">
                    {JSON.stringify(detailQuery.data.raw, null, 2)}
                  </pre>
                </TabsContent>
              </Tabs>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* DEMO Scenario Simulator Modal */}
      <Dialog open={simOpen} onOpenChange={setSimOpen}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-amber-500 dark:text-amber-400" />
              {t("events.simTitle")}
            </DialogTitle>
            <DialogDescription>
              Mecanismo explícito de demostración: genera eventos sintéticos marcados con{" "}
              <code className="font-mono text-slate-300">raw._demo = true</code> y los procesa por la
              tubería real de normalización y deduplicación.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4">
            <div className="space-y-2">
              <Label>Escenario táctico</Label>
              <div className="space-y-2">
                {SIMULATION_SCENARIOS.map((sc) => {
                  const meta = getSimulationScenarioMeta(sc, language);
                  const active = scenario === sc;
                  return (
                    <button
                      key={sc}
                      type="button"
                      onClick={() => setScenario(sc)}
                      className={`flex w-full flex-col rounded-lg border p-3 text-left transition ${
                        active
                          ? "border-cyan-500 bg-cyan-50 dark:bg-cyan-950/30"
                          : "border-slate-200 bg-slate-50 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-950/60 dark:hover:border-slate-700"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                          {meta.label}
                        </span>
                        <Badge className="font-mono text-[10px]">{meta.sources}</Badge>
                      </div>
                      <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
                        {meta.description}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="sim-minutes">Antigüedad inicial de la secuencia (minutos atrás)</Label>
              <Input
                id="sim-minutes"
                type="number"
                min={1}
                max={120}
                value={minutesAgo}
                onChange={(e) => setMinutesAgo(Math.max(1, Number(e.target.value) || 5))}
              />
            </div>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setSimOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button onClick={() => simulateMutation.mutate()} isLoading={simulateMutation.isPending}>
              <GitCommitHorizontal className="h-4 w-4" />
              {t("events.simInject")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Manual JSON Ingest Modal */}
      <Dialog open={manualOpen} onOpenChange={setManualOpen}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>{t("events.manualTitle")}</DialogTitle>
            <DialogDescription>
              Envía un evento o arreglo de eventos crudos hacia una fuente registrada para su
              normalización.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="manual-source">Fuente destino</Label>
              <Select
                id="manual-source"
                value={manualSourceId}
                onChange={(e) => setManualSourceId(e.target.value)}
              >
                <option value="">Seleccione una fuente...</option>
                {sourcesQuery.data?.items.map((s) => (
                  <option key={s.id} value={String(s.id)}>
                    {s.name} ({getSourceTypeLabel(s.source_type, language)})
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="manual-json">Carga JSON (objeto o lista)</Label>
              <Textarea
                id="manual-json"
                rows={8}
                className="font-mono text-xs"
                value={manualJson}
                onChange={(e) => setManualJson(e.target.value)}
              />
            </div>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setManualOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button
              onClick={() => manualIngestMutation.mutate()}
              isLoading={manualIngestMutation.isPending}
            >
              {t("events.manualSubmit")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
