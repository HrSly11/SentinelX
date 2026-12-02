import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Clock,
  ExternalLink,
  MessageSquarePlus,
  Network,
  ShieldAlert,
} from "lucide-react";
import { toast } from "sonner";
import {
  addAlertComment,
  escalateAlertToIncident,
  getAlert,
  patchAlert,
} from "@/api/cases";
import { listUserOptions } from "@/api/users";
import { usePermission } from "@/auth/AuthContext";
import { AiAnalysisPanel } from "@/components/common/AiAnalysisPanel";
import { PageHeader } from "@/components/common/PageHeader";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { CaseStatusBadge, RiskScoreBadge } from "@/components/common/StatusBadge";
import { ErrorState } from "@/components/common/States";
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
import { Textarea } from "@/components/ui/Textarea";
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime } from "@/lib/format";
import {
  CASE_STATUS_LABELS,
  SEVERITY_LABELS,
  getEventTypeLabel,
  getSourceTypeLabel,
} from "@/lib/labels";
import { CASE_STATUSES, SEVERITIES, type CaseStatus, type Severity } from "@/types/api";

export function AlertDetailPage() {
  const { id } = useParams<{ id: string }>();
  const alertId = Number(id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const canWriteAlert = usePermission("alerts:write");
  const canWriteIncident = usePermission("incidents:write");

  const [status, setStatus] = useState<CaseStatus>("new");
  const [severity, setSeverity] = useState<Severity>("medium");
  const [assignedToId, setAssignedToId] = useState<string>("");
  const [updateNote, setUpdateNote] = useState("");
  const [newComment, setNewComment] = useState("");

  const [escalateOpen, setEscalateOpen] = useState(false);
  const [incTitle, setIncTitle] = useState("");
  const [incDescription, setIncDescription] = useState("");
  const [incSeverity, setIncSeverity] = useState<Severity>("high");
  const [incAssignee, setIncAssignee] = useState<string>("");

  const alertQuery = useQuery({
    queryKey: ["alerts", "detail", alertId],
    queryFn: () => getAlert(alertId),
    enabled: !Number.isNaN(alertId),
  });

  const userOptionsQuery = useQuery({
    queryKey: ["users", "options"],
    queryFn: listUserOptions,
  });

  useEffect(() => {
    if (alertQuery.data) {
      setStatus(alertQuery.data.status);
      setSeverity(alertQuery.data.severity);
      setAssignedToId(
        alertQuery.data.assigned_to ? String(alertQuery.data.assigned_to.id) : ""
      );
      setIncTitle(`Incidente derivado: ${alertQuery.data.title}`);
      setIncDescription(alertQuery.data.description);
      setIncSeverity(alertQuery.data.severity);
      setIncAssignee(
        alertQuery.data.assigned_to ? String(alertQuery.data.assigned_to.id) : ""
      );
    }
  }, [alertQuery.data]);

  const patchMutation = useMutation({
    mutationFn: () =>
      patchAlert(alertId, {
        status,
        severity,
        assigned_to_id: assignedToId ? Number(assignedToId) : null,
        comment: updateNote.trim() || undefined,
      }),
    onSuccess: () => {
      setUpdateNote("");
      void queryClient.invalidateQueries({ queryKey: ["alerts"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Alerta actualizada y registrada en historial.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const commentMutation = useMutation({
    mutationFn: () => addAlertComment(alertId, newComment.trim()),
    onSuccess: () => {
      setNewComment("");
      void queryClient.invalidateQueries({ queryKey: ["alerts", "detail", alertId] });
      toast.success("Observación agregada.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const escalateMutation = useMutation({
    mutationFn: () =>
      escalateAlertToIncident(alertId, {
        title: incTitle.trim() || undefined,
        description: incDescription.trim() || undefined,
        severity: incSeverity,
        assigned_to_id: incAssignee ? Number(incAssignee) : null,
      }),
    onSuccess: (inc) => {
      setEscalateOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["alerts"] });
      void queryClient.invalidateQueries({ queryKey: ["incidents"] });
      toast.success(`Incidente ${inc.code} creado exitosamente.`);
      navigate(`/incidents/${inc.id}`);
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  if (alertQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-80 w-full" />
      </div>
    );
  }

  if (alertQuery.isError || !alertQuery.data) {
    return <ErrorState error={alertQuery.error} onRetry={() => void alertQuery.refetch()} />;
  }

  const alert = alertQuery.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Alerta ALR-${alert.id}: ${alert.title}`}
        description={alert.description}
        badge={
          <div className="flex items-center gap-2">
            <SeverityBadge severity={alert.severity} />
            <CaseStatusBadge status={alert.status} />
            <RiskScoreBadge score={alert.risk_score} />
          </div>
        }
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => navigate("/alerts")}>
              <ArrowLeft className="h-3.5 w-3.5" />
              Volver
            </Button>
            {alert.correlation_id && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => navigate(`/correlations/${alert.correlation_id}`)}
              >
                <Network className="h-3.5 w-3.5 text-cyan-400" />
                Correlación CORR-{alert.correlation_id}
              </Button>
            )}
            {canWriteIncident && (
              <Button size="sm" onClick={() => setEscalateOpen(true)}>
                <ShieldAlert className="h-3.5 w-3.5" />
                Escalar a incidente
              </Button>
            )}
          </>
        }
      />

      {alert.incident_ids.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-orange-800/60 bg-orange-950/25 px-4 py-2.5 text-xs text-orange-200">
          <span>Esta alerta está vinculada a incidentes formales:</span>
          {alert.incident_ids.map((incId) => (
            <Link
              key={incId}
              to={`/incidents/${incId}`}
              className="rounded border border-orange-700 bg-orange-950 px-2 py-0.5 font-mono font-semibold text-orange-300 hover:underline"
            >
              Ver incidente #{incId}
            </Link>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Triage & State Management */}
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle>Gestión y asignación</CardTitle>
            <CardDescription>
              Creada el {formatDateTime(alert.created_at)}
              {alert.resolved_at ? ` · Resuelta el ${formatDateTime(alert.resolved_at)}` : ""}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="al-status">Estado de atención</Label>
              <Select
                id="al-status"
                disabled={!canWriteAlert}
                value={status}
                onChange={(e) => setStatus(e.target.value as CaseStatus)}
              >
                {CASE_STATUSES.map((cs) => (
                  <option key={cs} value={cs}>
                    {CASE_STATUS_LABELS[cs]}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="al-sev">Severidad</Label>
              <Select
                id="al-sev"
                disabled={!canWriteAlert}
                value={severity}
                onChange={(e) => setSeverity(e.target.value as Severity)}
              >
                {SEVERITIES.map((s) => (
                  <option key={s} value={s}>
                    {SEVERITY_LABELS[s]}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="al-assignee">Analista asignado</Label>
              <Select
                id="al-assignee"
                disabled={!canWriteAlert}
                value={assignedToId}
                onChange={(e) => setAssignedToId(e.target.value)}
              >
                <option value="">Sin asignar</option>
                {userOptionsQuery.data?.map((u) => (
                  <option key={u.id} value={String(u.id)}>
                    {u.full_name} (@{u.username})
                  </option>
                ))}
              </Select>
            </div>

            {canWriteAlert && (
              <>
                <div className="space-y-1.5">
                  <Label htmlFor="al-note">Justificación del cambio (opcional)</Label>
                  <Input
                    id="al-note"
                    placeholder="Motivo de reclasificación o cierre..."
                    value={updateNote}
                    onChange={(e) => setUpdateNote(e.target.value)}
                  />
                </div>
                <Button
                  className="w-full"
                  onClick={() => patchMutation.mutate()}
                  isLoading={patchMutation.isPending}
                >
                  Guardar actualización
                </Button>
              </>
            )}
          </CardContent>
        </Card>

        {/* Comments & History Timeline */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-cyan-400" />
              Bitácora del caso y observaciones ({alert.history.length})
            </CardTitle>
            <CardDescription>
              Registro cronológico auditable de cambios de estado, asignaciones y notas técnicas
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {canWriteAlert && (
              <div className="flex flex-col gap-2 sm:flex-row">
                <Textarea
                  rows={2}
                  placeholder="Registrar hallazgo de investigación u observación..."
                  value={newComment}
                  onChange={(e) => setNewComment(e.target.value)}
                />
                <Button
                  variant="secondary"
                  disabled={!newComment.trim()}
                  isLoading={commentMutation.isPending}
                  onClick={() => commentMutation.mutate()}
                  className="shrink-0 self-end"
                >
                  <MessageSquarePlus className="h-4 w-4" />
                  Comentar
                </Button>
              </div>
            )}

            <div className="max-h-72 space-y-2.5 overflow-y-auto pr-1">
              {alert.history.length === 0 ? (
                <p className="text-xs text-slate-400">Sin entradas de historial.</p>
              ) : (
                alert.history.map((entry) => (
                  <div
                    key={entry.id}
                    className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-200">
                        {entry.user ? `${entry.user.full_name} (@${entry.user.username})` : "Sistema"}
                        {" · "}
                        <span className="font-mono text-cyan-300">{entry.action}</span>
                      </span>
                      <span className="font-mono text-[11px] text-slate-400">
                        {formatDateTime(entry.created_at)}
                      </span>
                    </div>
                    {(entry.old_value || entry.new_value) && (
                      <p className="mt-1 font-mono text-[11px] text-slate-400">
                        {entry.field ? `${entry.field}: ` : ""}
                        {entry.old_value ?? "—"} →{" "}
                        <span className="text-slate-200">{entry.new_value ?? "—"}</span>
                      </p>
                    )}
                    {entry.comment && <p className="mt-1.5 text-slate-200">{entry.comment}</p>}
                  </div>
                ))
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* AI Summary */}
      {alert.ai_analysis && (
        <AiAnalysisPanel
          analysis={alert.ai_analysis}
          onSelectEventId={(eid) => navigate(`/events/${eid}`)}
        />
      )}

      {/* Originating Events */}
      <Card>
        <CardHeader>
          <CardTitle>Eventos de origen asociados ({alert.events.length})</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>ID</TableHead>
                <TableHead>Ocurrencia</TableHead>
                <TableHead>Fuente</TableHead>
                <TableHead>Tipo</TableHead>
                <TableHead>Severidad</TableHead>
                <TableHead>Entidades</TableHead>
                <TableHead>Mensaje</TableHead>
                <TableHead className="text-right">Ver</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {alert.events.map((ev) => (
                <TableRow key={ev.id}>
                  <TableCell className="font-mono text-xs text-cyan-300">EVT-{ev.id}</TableCell>
                  <TableCell className="font-mono text-xs">
                    {formatDateTime(ev.occurred_at)}
                  </TableCell>
                  <TableCell className="text-xs">
                    {ev.source_name} ({getSourceTypeLabel(ev.source_type)})
                  </TableCell>
                  <TableCell className="text-xs">{getEventTypeLabel(ev.event_type)}</TableCell>
                  <TableCell>
                    <SeverityBadge severity={ev.severity} />
                  </TableCell>
                  <TableCell className="font-mono text-xs">
                    {[ev.src_ip, ev.username, ev.hostname].filter(Boolean).join(" · ") || "—"}
                  </TableCell>
                  <TableCell className="max-w-xs truncate text-xs text-slate-300">
                    {ev.message}
                  </TableCell>
                  <TableCell className="text-right">
                    <Link
                      to={`/events/${ev.id}`}
                      className="inline-flex items-center gap-1 text-xs text-cyan-400 hover:underline"
                    >
                      Inspeccionar
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Escalate to Incident Modal */}
      <Dialog open={escalateOpen} onOpenChange={setEscalateOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Escalar alerta ALR-{alert.id} a incidente</DialogTitle>
            <DialogDescription>
              Se abrirá un expediente formal de respuesta a incidentes (código INC-AAAA-NNNN)
              vinculado a esta alerta.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="esc-title">Título del incidente</Label>
              <Input
                id="esc-title"
                value={incTitle}
                onChange={(e) => setIncTitle(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="esc-desc">Descripción inicial</Label>
              <Textarea
                id="esc-desc"
                rows={3}
                value={incDescription}
                onChange={(e) => setIncDescription(e.target.value)}
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="esc-sev">Severidad</Label>
                <Select
                  id="esc-sev"
                  value={incSeverity}
                  onChange={(e) => setIncSeverity(e.target.value as Severity)}
                >
                  {SEVERITIES.map((s) => (
                    <option key={s} value={s}>
                      {SEVERITY_LABELS[s]}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="esc-user">Responsable</Label>
                <Select
                  id="esc-user"
                  value={incAssignee}
                  onChange={(e) => setIncAssignee(e.target.value)}
                >
                  <option value="">Sin asignar</option>
                  {userOptionsQuery.data?.map((u) => (
                    <option key={u.id} value={String(u.id)}>
                      {u.full_name}
                    </option>
                  ))}
                </Select>
              </div>
            </div>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setEscalateOpen(false)}>
              Cancelar
            </Button>
            <Button
              onClick={() => escalateMutation.mutate()}
              isLoading={escalateMutation.isPending}
            >
              Crear incidente formal
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
