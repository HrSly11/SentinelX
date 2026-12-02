import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ClipboardList, Clock, ExternalLink, PlusCircle } from "lucide-react";
import { toast } from "sonner";
import { addIncidentAction, getIncident, patchIncident } from "@/api/cases";
import { listUserOptions } from "@/api/users";
import { usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { CaseStatusBadge, RiskScoreBadge } from "@/components/common/StatusBadge";
import { ErrorState } from "@/components/common/States";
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
import { Textarea } from "@/components/ui/Textarea";
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime } from "@/lib/format";
import {
  CASE_STATUS_LABELS,
  INCIDENT_ACTION_TYPE_LABELS,
  SEVERITY_LABELS,
} from "@/lib/labels";
import {
  CASE_STATUSES,
  INCIDENT_ACTION_TYPES,
  SEVERITIES,
  type CaseStatus,
  type IncidentActionType,
  type Severity,
} from "@/types/api";

export function IncidentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const incidentId = Number(id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const canWrite = usePermission("incidents:write");

  const [status, setStatus] = useState<CaseStatus>("new");
  const [severity, setSeverity] = useState<Severity>("high");
  const [assignedToId, setAssignedToId] = useState<string>("");
  const [resolution, setResolution] = useState("");
  const [comment, setComment] = useState("");

  const [actionType, setActionType] = useState<IncidentActionType>("investigation");
  const [actionDesc, setActionDesc] = useState("");

  const incidentQuery = useQuery({
    queryKey: ["incidents", "detail", incidentId],
    queryFn: () => getIncident(incidentId),
    enabled: !Number.isNaN(incidentId),
  });

  const userOptionsQuery = useQuery({
    queryKey: ["users", "options"],
    queryFn: listUserOptions,
  });

  useEffect(() => {
    if (incidentQuery.data) {
      setStatus(incidentQuery.data.status);
      setSeverity(incidentQuery.data.severity);
      setAssignedToId(
        incidentQuery.data.assigned_to ? String(incidentQuery.data.assigned_to.id) : ""
      );
      setResolution(incidentQuery.data.resolution ?? "");
    }
  }, [incidentQuery.data]);

  const patchMutation = useMutation({
    mutationFn: async () => {
      if (status === "resolved" && !resolution.trim()) {
        throw new Error(
          "Para marcar el incidente como resuelto es obligatorio documentar el resumen de resolución."
        );
      }
      return patchIncident(incidentId, {
        status,
        severity,
        assigned_to_id: assignedToId ? Number(assignedToId) : null,
        resolution: resolution.trim() || undefined,
        comment: comment.trim() || undefined,
      });
    },
    onSuccess: () => {
      setComment("");
      void queryClient.invalidateQueries({ queryKey: ["incidents"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Expediente de incidente actualizado.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const actionMutation = useMutation({
    mutationFn: () =>
      addIncidentAction(incidentId, {
        action_type: actionType,
        description: actionDesc.trim(),
      }),
    onSuccess: () => {
      setActionDesc("");
      void queryClient.invalidateQueries({ queryKey: ["incidents", "detail", incidentId] });
      toast.success("Acción de respuesta registrada en la bitácora del incidente.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  if (incidentQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-80 w-full" />
      </div>
    );
  }

  if (incidentQuery.isError || !incidentQuery.data) {
    return (
      <ErrorState error={incidentQuery.error} onRetry={() => void incidentQuery.refetch()} />
    );
  }

  const inc = incidentQuery.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${inc.code}: ${inc.title}`}
        description={inc.description}
        badge={
          <div className="flex items-center gap-2">
            <SeverityBadge severity={inc.severity} />
            <CaseStatusBadge status={inc.status} />
          </div>
        }
        actions={
          <Button variant="outline" size="sm" onClick={() => navigate("/incidents")}>
            <ArrowLeft className="h-3.5 w-3.5" />
            Volver a incidentes
          </Button>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Status & Resolution Form */}
        <Card>
          <CardHeader>
            <CardTitle>Estado y cierre del expediente</CardTitle>
            <CardDescription>
              Abierto el {formatDateTime(inc.opened_at)}
              {inc.created_by ? ` por ${inc.created_by.full_name}` : ""}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="inc-status">Estado</Label>
              <Select
                id="inc-status"
                disabled={!canWrite}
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
              <Label htmlFor="inc-sev">Severidad</Label>
              <Select
                id="inc-sev"
                disabled={!canWrite}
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
              <Label htmlFor="inc-assignee">Analista líder</Label>
              <Select
                id="inc-assignee"
                disabled={!canWrite}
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

            <div className="space-y-1.5">
              <Label htmlFor="inc-resolution">
                Resumen de resolución {status === "resolved" && <span className="text-rose-400">*</span>}
              </Label>
              <Textarea
                id="inc-resolution"
                disabled={!canWrite}
                rows={3}
                placeholder="Causa raíz, medidas aplicadas y validación de cierre..."
                value={resolution}
                onChange={(e) => setResolution(e.target.value)}
              />
            </div>

            {canWrite && (
              <>
                <div className="space-y-1.5">
                  <Label htmlFor="inc-comment">Nota de actualización (opcional)</Label>
                  <Input
                    id="inc-comment"
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                  />
                </div>
                <Button
                  className="w-full"
                  onClick={() => patchMutation.mutate()}
                  isLoading={patchMutation.isPending}
                >
                  Actualizar expediente
                </Button>
              </>
            )}
          </CardContent>
        </Card>

        {/* Response Actions & Timeline */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ClipboardList className="h-4 w-4 text-cyan-400" />
              Acciones de respuesta e historial ({inc.history.length})
            </CardTitle>
            <CardDescription>
              Documente medidas de investigación, contención, erradicación, resolución o notas
              operativas
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {canWrite && (
              <div className="space-y-2.5 rounded-lg border border-slate-800 bg-slate-950/60 p-3">
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="space-y-1">
                    <Label htmlFor="act-type">Fase de respuesta</Label>
                    <Select
                      id="act-type"
                      value={actionType}
                      onChange={(e) => setActionType(e.target.value as IncidentActionType)}
                    >
                      {INCIDENT_ACTION_TYPES.map((at) => (
                        <option key={at} value={at}>
                          {INCIDENT_ACTION_TYPE_LABELS[at]}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div className="space-y-1 sm:col-span-2">
                    <Label htmlFor="act-desc">Detalle técnico ejecutado</Label>
                    <div className="flex gap-2">
                      <Input
                        id="act-desc"
                        placeholder="ej. Aislamiento de host en EDR y revocación de sesión VPN..."
                        value={actionDesc}
                        onChange={(e) => setActionDesc(e.target.value)}
                      />
                      <Button
                        variant="secondary"
                        disabled={!actionDesc.trim()}
                        isLoading={actionMutation.isPending}
                        onClick={() => actionMutation.mutate()}
                      >
                        <PlusCircle className="h-4 w-4" />
                        Registrar
                      </Button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
              {inc.history.length === 0 ? (
                <p className="text-xs text-slate-400">Sin movimientos registrados.</p>
              ) : (
                inc.history.map((entry) => (
                  <div
                    key={entry.id}
                    className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Clock className="h-3.5 w-3.5 text-slate-400" />
                        <span className="font-semibold text-slate-200">
                          {entry.user ? entry.user.full_name : "Sistema"}
                        </span>
                        <span className="font-mono text-cyan-300">{entry.action}</span>
                        {entry.action_type && (
                          <Badge className="border-cyan-800/70 bg-cyan-950/60 text-[10px] text-cyan-300">
                            {INCIDENT_ACTION_TYPE_LABELS[
                              entry.action_type as IncidentActionType
                            ] ?? entry.action_type}
                          </Badge>
                        )}
                      </div>
                      <span className="font-mono text-[11px] text-slate-400">
                        {formatDateTime(entry.created_at)}
                      </span>
                    </div>
                    {(entry.old_value || entry.new_value) && (
                      <p className="mt-1 font-mono text-[11px] text-slate-400">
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

      {/* Linked Alerts */}
      <Card>
        <CardHeader>
          <CardTitle>Alertas vinculadas ({inc.alerts.length})</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {inc.alerts.length === 0 ? (
            <p className="p-6 text-center text-xs text-slate-400">
              No hay alertas vinculadas a este incidente.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID Alerta</TableHead>
                  <TableHead>Título</TableHead>
                  <TableHead>Severidad / Riesgo</TableHead>
                  <TableHead>Estado</TableHead>
                  <TableHead>Creada</TableHead>
                  <TableHead className="text-right">Ver</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {inc.alerts.map((al) => (
                  <TableRow key={al.id}>
                    <TableCell className="font-mono text-xs text-cyan-300">ALR-{al.id}</TableCell>
                    <TableCell className="text-xs font-medium text-slate-100">{al.title}</TableCell>
                    <TableCell>
                      <div className="flex items-center gap-1.5">
                        <SeverityBadge severity={al.severity} />
                        <RiskScoreBadge score={al.risk_score} />
                      </div>
                    </TableCell>
                    <TableCell>
                      <CaseStatusBadge status={al.status} />
                    </TableCell>
                    <TableCell className="font-mono text-xs text-slate-400">
                      {formatDateTime(al.created_at)}
                    </TableCell>
                    <TableCell className="text-right">
                      <Link
                        to={`/alerts/${al.id}`}
                        className="inline-flex items-center gap-1 text-xs text-cyan-400 hover:underline"
                      >
                        Abrir alerta
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
