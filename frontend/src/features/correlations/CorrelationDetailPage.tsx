import { useMemo } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { ArrowLeft, ExternalLink, Network, Siren } from "lucide-react";
import { toast } from "sonner";
import {
  analyzeCorrelation,
  getCorrelation,
  updateCorrelationStatus,
} from "@/api/correlations";
import { usePermission } from "@/auth/AuthContext";
import { AiAnalysisPanel } from "@/components/common/AiAnalysisPanel";
import { PageHeader } from "@/components/common/PageHeader";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import {
  CorrelationStatusBadge,
  RiskScoreBadge,
} from "@/components/common/StatusBadge";
import { ErrorState } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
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
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime, formatShortDateTime } from "@/lib/format";
import {
  SEVERITY_HEX_COLORS,
  getCorrelationStatusLabel,
  getEventTypeLabel,
  getGroupKeyTypeLabel,
  getSourceTypeLabel,
} from "@/lib/labels";
import {
  CORRELATION_STATUSES,
  type CorrelationDetail,
  type CorrelationStatus,
  type Language,
  type Severity,
} from "@/types/api";

function buildFlowGraph(
  detail: CorrelationDetail,
  isDark: boolean,
  language: Language,
  pivotLabel: string
): { nodes: Node[]; edges: Edge[] } {
  const entities = detail.graph.nodes.filter((n) => n.type === "entity");
  const events = detail.graph.nodes.filter((n) => n.type === "event");
  const sources = detail.graph.nodes.filter((n) => n.type === "source");

  const centerOffset = (index: number, count: number, gap: number) =>
    (index - (count - 1) / 2) * gap + 220;

  const flowNodes: Node[] = [
    ...entities.map((n, idx) => ({
      id: n.id,
      position: { x: 40, y: centerOffset(idx, entities.length, 110) },
      data: { label: `${pivotLabel}\n${n.label}` },
      style: {
        background: isDark ? "#083344" : "#ecfeff",
        color: isDark ? "#ecfeff" : "#155e75",
        border: isDark ? "1.5px solid #06b6d4" : "1.5px solid #0891b2",
        borderRadius: "10px",
        padding: "10px 14px",
        fontSize: "12px",
        fontFamily: "JetBrains Mono, monospace",
        fontWeight: 600,
        whiteSpace: "pre-line",
        width: 210,
      },
    })),
    ...events.map((n, idx) => {
      const borderColor = SEVERITY_HEX_COLORS[(n.severity as Severity) ?? "medium"] ?? "#38bdf8";
      return {
        id: n.id,
        position: { x: 340, y: centerOffset(idx, events.length, 86) },
        data: { label: n.label },
        style: {
          background: isDark ? "#0f172a" : "#ffffff",
          color: isDark ? "#e2e8f0" : "#0f172a",
          border: `1.5px solid ${borderColor}`,
          borderRadius: "8px",
          padding: "8px 12px",
          fontSize: "11px",
          width: 240,
        },
      };
    }),
    ...sources.map((n, idx) => ({
      id: n.id,
      position: { x: 670, y: centerOffset(idx, sources.length, 105) },
      data: {
        label: n.source_type
          ? `${n.label}\n(${getSourceTypeLabel(n.source_type, language)})`
          : n.label,
      },
      style: {
        background: isDark ? "#1e1b4b" : "#eef2ff",
        color: isDark ? "#e0e7ff" : "#312e81",
        border: isDark ? "1.5px solid #6366f1" : "1.5px solid #4f46e5",
        borderRadius: "10px",
        padding: "10px 12px",
        fontSize: "11px",
        fontWeight: 600,
        whiteSpace: "pre-line",
        width: 200,
      },
    })),
  ];

  const edgeColor = isDark ? "#38bdf8" : "#0284c7";
  const flowEdges: Edge[] = detail.graph.edges.map((edge) => ({
    id: edge.id,
    source: edge.source,
    target: edge.target,
    label: edge.label,
    animated: true,
    style: { stroke: edgeColor, strokeWidth: 1.5 },
    labelStyle: { fill: isDark ? "#94a3b8" : "#475569", fontSize: 10 },
    markerEnd: { type: MarkerType.ArrowClosed, color: edgeColor },
  }));

  return { nodes: flowNodes, edges: flowEdges };
}

export function CorrelationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const correlationId = Number(id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { isDark } = useTheme();
  const { language, t } = useI18n();

  const canWriteCorrelation = usePermission("correlations:write");
  const canWriteAi = usePermission("ai:write");

  const detailQuery = useQuery({
    queryKey: ["correlations", "detail", correlationId],
    queryFn: () => getCorrelation(correlationId),
    enabled: !Number.isNaN(correlationId),
  });

  const statusMutation = useMutation({
    mutationFn: (status: CorrelationStatus) => updateCorrelationStatus(correlationId, status),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["correlations"] });
      toast.success(
        language === "en" ? "Correlation status updated." : "Estado de correlación actualizado."
      );
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const analyzeMutation = useMutation({
    mutationFn: () => analyzeCorrelation(correlationId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["correlations", "detail", correlationId] });
      void queryClient.invalidateQueries({ queryKey: ["ai"] });
      toast.success(
        language === "en"
          ? "Contextual AI analysis regenerated."
          : "Análisis contextual regenerado correctamente."
      );
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const pivotLabel = t("correlations.detail.pivot");
  const graphElements = useMemo(
    () =>
      detailQuery.data
        ? buildFlowGraph(detailQuery.data, isDark, language, pivotLabel)
        : { nodes: [], edges: [] },
    [detailQuery.data, isDark, language, pivotLabel]
  );

  if (detailQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (detailQuery.isError || !detailQuery.data) {
    return <ErrorState error={detailQuery.error} onRetry={() => void detailQuery.refetch()} />;
  }

  const corr = detailQuery.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`CORR-${corr.id}: ${corr.rule_name || t("correlations.detail.multiSource")}`}
        description={corr.summary}
        badge={
          <div className="flex items-center gap-2">
            <SeverityBadge severity={corr.severity} />
            <RiskScoreBadge score={corr.risk_score} />
            <CorrelationStatusBadge status={corr.status} />
          </div>
        }
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => navigate("/correlations")}>
              <ArrowLeft className="h-3.5 w-3.5" />
              {t("common.back")}
            </Button>
            {corr.alert_id && (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => navigate(`/alerts/${corr.alert_id}`)}
              >
                <Siren className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400" />
                {t("correlations.detail.goToAlert", { id: corr.alert_id })}
              </Button>
            )}
            {canWriteCorrelation && (
              <div className="w-44">
                <Select
                  aria-label="Cambiar estado de correlación"
                  value={corr.status}
                  disabled={statusMutation.isPending}
                  onChange={(e) => statusMutation.mutate(e.target.value as CorrelationStatus)}
                >
                  {CORRELATION_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {getCorrelationStatusLabel(st, language)}
                    </option>
                  ))}
                </Select>
              </div>
            )}
          </>
        }
      />

      {/* Metadata overview */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <span className="text-xs text-slate-500 dark:text-slate-400">
            {t("correlations.detail.pivot")}
          </span>
          <p className="mt-1 font-mono text-sm font-semibold text-cyan-700 dark:text-cyan-300">
            {getGroupKeyTypeLabel(corr.group_key_type, language)}: {corr.group_key_value}
          </p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500 dark:text-slate-400">
            {t("correlations.detail.window")}
          </span>
          <p className="mt-1 font-mono text-xs text-slate-800 dark:text-slate-200">
            {formatShortDateTime(corr.window_start)} → {formatShortDateTime(corr.window_end)}
          </p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500 dark:text-slate-400">
            {t("correlations.detail.crossedSensors", { count: corr.source_types.length })}
          </span>
          <div className="mt-1.5 flex flex-wrap gap-1">
            {corr.source_types.map((st) => (
              <Badge key={st} className="text-[11px]">
                {getSourceTypeLabel(st, language)}
              </Badge>
            ))}
          </div>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500 dark:text-slate-400">
            {t("correlations.detail.linkedEvents")}
          </span>
          <p className="mt-1 font-mono text-lg font-bold text-slate-900 dark:text-slate-100">
            {corr.event_count}
          </p>
        </Card>
      </div>

      {/* Interactive Correlation Map (@xyflow/react) */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Network className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
            <CardTitle>{t("correlations.detail.mapTitle")}</CardTitle>
          </div>
          <CardDescription>{t("correlations.detail.mapDesc")}</CardDescription>
        </CardHeader>
        <CardContent>
          {graphElements.nodes.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500 dark:text-slate-400">
              {t("correlations.detail.noNodes")}
            </p>
          ) : (
            <div className="h-[420px] w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950">
              <ReactFlow
                nodes={graphElements.nodes}
                edges={graphElements.edges}
                fitView
                fitViewOptions={{ padding: 0.2 }}
                nodesConnectable={false}
              >
                <Background color={isDark ? "#1e293b" : "#cbd5e1"} gap={20} />
                <Controls showInteractive={false} />
              </ReactFlow>
            </div>
          )}
        </CardContent>
      </Card>

      {/* AI Narrative & Analysis Panel */}
      <AiAnalysisPanel
        analysis={corr.ai_analysis}
        canReanalyze={canWriteAi}
        isReanalyzing={analyzeMutation.isPending}
        onReanalyze={() => analyzeMutation.mutate()}
        onSelectEventId={(eid) => navigate(`/events/${eid}`)}
      />

      {/* Correlated Events Table */}
      <Card>
        <CardHeader>
          <CardTitle>
            {t("correlations.detail.eventsTitle", { count: corr.events.length })}
          </CardTitle>
          <CardDescription>{t("correlations.detail.eventsDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("events.col.eventType")}</TableHead>
                <TableHead>{t("events.col.idDate")}</TableHead>
                <TableHead>{t("events.col.source")}</TableHead>
                <TableHead>{t("events.col.eventType")}</TableHead>
                <TableHead>{t("events.col.severity")}</TableHead>
                <TableHead>{t("events.col.entities")}</TableHead>
                <TableHead>{t("events.col.message")}</TableHead>
                <TableHead className="text-right">{t("common.inspect")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {corr.events.map((ev) => (
                <TableRow key={ev.id}>
                  <TableCell className="font-mono text-xs font-semibold text-cyan-700 dark:text-cyan-300">
                    EVT-{ev.id}
                  </TableCell>
                  <TableCell className="font-mono text-xs text-slate-700 dark:text-slate-300">
                    {formatDateTime(ev.occurred_at)}
                  </TableCell>
                  <TableCell className="text-xs">
                    {ev.source_name}
                    <span className="block text-[10px] text-slate-500">
                      {getSourceTypeLabel(ev.source_type, language)}
                    </span>
                  </TableCell>
                  <TableCell className="text-xs">
                    {getEventTypeLabel(ev.event_type, language)}
                  </TableCell>
                  <TableCell>
                    <SeverityBadge severity={ev.severity} />
                  </TableCell>
                  <TableCell className="font-mono text-xs">
                    <div>{ev.src_ip || "—"}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">
                      {[ev.username, ev.hostname].filter(Boolean).join(" @ ") || "—"}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-xs truncate text-xs text-slate-700 dark:text-slate-300">
                    {ev.message}
                  </TableCell>
                  <TableCell className="text-right">
                    <Link
                      to={`/events/${ev.id}`}
                      className="inline-flex items-center gap-1 text-xs font-medium text-cyan-700 hover:underline dark:text-cyan-400"
                    >
                      {t("common.detail")}
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
