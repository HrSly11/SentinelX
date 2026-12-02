import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Edit3, GitBranch, Plus, Trash2, X } from "lucide-react";
import { toast } from "sonner";
import {
  createCorrelationRule,
  deleteCorrelationRule,
  listCorrelationRules,
  toggleCorrelationRule,
  updateCorrelationRule,
} from "@/api/correlations";
import { usePermission } from "@/auth/AuthContext";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { PageHeader } from "@/components/common/PageHeader";
import { SeverityBadge } from "@/components/common/SeverityBadge";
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
import { Switch } from "@/components/ui/Switch";
import { Textarea } from "@/components/ui/Textarea";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import {
  EVENT_TYPE_LABELS,
  GROUP_KEY_TYPE_LABELS,
  SEVERITY_LABELS,
  SOURCE_TYPE_LABELS,
  getEventTypeLabel,
  getSourceTypeLabel,
} from "@/lib/labels";
import {
  EVENT_TYPES,
  GROUP_KEY_TYPES,
  SEVERITIES,
  SOURCE_TYPES,
  type CorrelationRule,
  type CorrelationRuleUpsert,
  type GroupKeyType,
  type RuleCondition,
  type Severity,
} from "@/types/api";

const DEFAULT_RULE_FORM: CorrelationRuleUpsert = {
  name: "",
  description: "",
  is_enabled: true,
  group_by: "username",
  window_minutes: 15,
  min_source_types: 2,
  required_source_types: [],
  conditions: [],
  min_events: 2,
  base_severity: "medium",
  base_score: 50,
  suppression_minutes: 30,
};

export function RulesPage() {
  const { language, t } = useI18n();
  const canWrite = usePermission("rules:write");
  const queryClient = useQueryClient();

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<CorrelationRule | null>(null);
  const [formState, setFormState] = useState<CorrelationRuleUpsert>(DEFAULT_RULE_FORM);
  const [ruleToDelete, setRuleToDelete] = useState<CorrelationRule | null>(null);

  const rulesQuery = useQuery({
    queryKey: ["correlation-rules"],
    queryFn: listCorrelationRules,
  });

  const toggleMutation = useMutation({
    mutationFn: (id: number) => toggleCorrelationRule(id),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ["correlation-rules"] });
      toast.success(
        `Regla "${updated.name}" ${updated.is_enabled ? "habilitada" : "deshabilitada"}.`
      );
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!formState.name.trim()) {
        throw new Error("El nombre de la regla es obligatorio.");
      }
      if (editingRule) {
        return updateCorrelationRule(editingRule.id, formState);
      }
      return createCorrelationRule(formState);
    },
    onSuccess: () => {
      setDialogOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["correlation-rules"] });
      toast.success(editingRule ? "Regla actualizada." : "Regla de correlación creada.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteCorrelationRule(id),
    onSuccess: () => {
      setRuleToDelete(null);
      void queryClient.invalidateQueries({ queryKey: ["correlation-rules"] });
      toast.success("Regla eliminada.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const openCreate = () => {
    setEditingRule(null);
    setFormState(DEFAULT_RULE_FORM);
    setDialogOpen(true);
  };

  const openEdit = (rule: CorrelationRule) => {
    setEditingRule(rule);
    setFormState({
      name: rule.name,
      description: rule.description,
      is_enabled: rule.is_enabled,
      group_by: rule.group_by,
      window_minutes: rule.window_minutes,
      min_source_types: rule.min_source_types,
      required_source_types: [...rule.required_source_types],
      conditions: rule.conditions.map((c) => ({
        source_type: c.source_type,
        event_types: [...c.event_types],
        min_count: c.min_count,
      })),
      min_events: rule.min_events,
      base_severity: rule.base_severity,
      base_score: rule.base_score,
      suppression_minutes: rule.suppression_minutes,
    });
    setDialogOpen(true);
  };

  const toggleRequiredSource = (sourceType: string) => {
    setFormState((prev) => {
      const exists = prev.required_source_types.includes(sourceType);
      return {
        ...prev,
        required_source_types: exists
          ? prev.required_source_types.filter((s) => s !== sourceType)
          : [...prev.required_source_types, sourceType],
      };
    });
  };

  const addCondition = () => {
    setFormState((prev) => ({
      ...prev,
      conditions: [
        ...prev.conditions,
        { source_type: "vpn", event_types: ["vpn_connect"], min_count: 1 },
      ],
    }));
  };

  const updateCondition = (index: number, patch: Partial<RuleCondition>) => {
    setFormState((prev) => ({
      ...prev,
      conditions: prev.conditions.map((cond, idx) => (idx === index ? { ...cond, ...patch } : cond)),
    }));
  };

  const toggleConditionEventType = (index: number, eventType: string) => {
    setFormState((prev) => ({
      ...prev,
      conditions: prev.conditions.map((cond, idx) => {
        if (idx !== index) return cond;
        const has = cond.event_types.includes(eventType);
        return {
          ...cond,
          event_types: has
            ? cond.event_types.filter((et) => et !== eventType)
            : [...cond.event_types, eventType],
        };
      }),
    }));
  };

  const removeCondition = (index: number) => {
    setFormState((prev) => ({
      ...prev,
      conditions: prev.conditions.filter((_, idx) => idx !== index),
    }));
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("rules.title")}
        description={t("rules.description")}
        actions={
          canWrite ? (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Nueva regla
            </Button>
          ) : undefined
        }
      />

      <Card>
        {rulesQuery.isLoading ? (
          <TableSkeleton rows={5} />
        ) : rulesQuery.isError ? (
          <div className="p-4">
            <ErrorState error={rulesQuery.error} onRetry={() => void rulesQuery.refetch()} />
          </div>
        ) : (rulesQuery.data ?? []).length === 0 ? (
          <EmptyState
            icon={<GitBranch className="h-5 w-5" />}
            title="No hay reglas de correlación configuradas"
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Estado</TableHead>
                <TableHead>Regla</TableHead>
                <TableHead>Agrupación / Ventana</TableHead>
                <TableHead>Requisitos de fuentes y condiciones</TableHead>
                <TableHead>Severidad / Score base</TableHead>
                <TableHead>Supresión</TableHead>
                {canWrite && <TableHead className="text-right">Acciones</TableHead>}
              </TableRow>
            </TableHeader>
            <TableBody>
              {rulesQuery.data?.map((rule) => (
                <TableRow key={rule.id}>
                  <TableCell>
                    <Switch
                      checked={rule.is_enabled}
                      disabled={!canWrite || toggleMutation.isPending}
                      onCheckedChange={() => toggleMutation.mutate(rule.id)}
                      aria-label={`Alternar regla ${rule.name}`}
                    />
                  </TableCell>
                  <TableCell className="max-w-xs">
                    <div className="font-semibold text-slate-100">{rule.name}</div>
                    <div className="text-xs text-slate-400">{rule.description}</div>
                  </TableCell>
                  <TableCell className="text-xs">
                    <div className="font-medium text-cyan-300">
                      {GROUP_KEY_TYPE_LABELS[rule.group_by]}
                    </div>
                    <div className="font-mono text-[11px] text-slate-400">
                      {rule.window_minutes} min · mín. {rule.min_events} eventos
                    </div>
                  </TableCell>
                  <TableCell>
                    <div className="space-y-1 text-xs">
                      <div className="text-slate-300">
                        Mín. <span className="font-mono font-semibold">{rule.min_source_types}</span>{" "}
                        tipos de fuente
                        {rule.required_source_types.length > 0 && (
                          <span>
                            {" "}
                            (
                            {rule.required_source_types
                              .map((st) => getSourceTypeLabel(st, language))
                              .join(" + ")}
                            )
                          </span>
                        )}
                      </div>
                      {rule.conditions.length > 0 && (
                        <div className="flex flex-wrap gap-1">
                          {rule.conditions.map((c, idx) => (
                            <Badge key={idx} className="text-[10px]">
                              {getSourceTypeLabel(c.source_type, language)}: ≥{c.min_count} (
                              {c.event_types
                                .map((et) => getEventTypeLabel(et, language))
                                .join(", ")}
                              )
                            </Badge>
                          ))}
                        </div>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <SeverityBadge severity={rule.base_severity} />
                      <span className="font-mono text-xs text-slate-300">Base {rule.base_score}</span>
                    </div>
                  </TableCell>
                  <TableCell className="font-mono text-xs text-slate-400">
                    {rule.suppression_minutes} min
                  </TableCell>
                  {canWrite && (
                    <TableCell className="text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          title="Editar regla"
                          onClick={() => openEdit(rule)}
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          title="Eliminar regla"
                          onClick={() => setRuleToDelete(rule)}
                        >
                          <Trash2 className="h-3.5 w-3.5 text-rose-400" />
                        </Button>
                      </div>
                    </TableCell>
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Card>

      {/* Rule Create/Edit Modal */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {editingRule ? `Editar regla: ${editingRule.name}` : "Crear regla de correlación"}
            </DialogTitle>
            <DialogDescription>
              Defina la entidad de agrupación, los sensores requeridos y las condiciones mínimas de
              activación.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="rule-name">Nombre de la regla</Label>
                <Input
                  id="rule-name"
                  value={formState.name}
                  onChange={(e) => setFormState((p) => ({ ...p, name: e.target.value }))}
                  placeholder="ej. Compromiso de credenciales vía VPN"
                />
              </div>

              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="rule-desc">Descripción técnica</Label>
                <Textarea
                  id="rule-desc"
                  rows={2}
                  value={formState.description}
                  onChange={(e) => setFormState((p) => ({ ...p, description: e.target.value }))}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rule-group">Agrupar por entidad</Label>
                <Select
                  id="rule-group"
                  value={formState.group_by}
                  onChange={(e) =>
                    setFormState((p) => ({ ...p, group_by: e.target.value as GroupKeyType }))
                  }
                >
                  {GROUP_KEY_TYPES.map((gk) => (
                    <option key={gk} value={gk}>
                      {GROUP_KEY_TYPE_LABELS[gk]}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rule-window">Ventana temporal (minutos)</Label>
                <Input
                  id="rule-window"
                  type="number"
                  min={1}
                  value={formState.window_minutes}
                  onChange={(e) =>
                    setFormState((p) => ({
                      ...p,
                      window_minutes: Math.max(1, Number(e.target.value) || 15),
                    }))
                  }
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rule-min-sources">Mínimo de tipos de fuente distintos</Label>
                <Input
                  id="rule-min-sources"
                  type="number"
                  min={1}
                  max={5}
                  value={formState.min_source_types}
                  onChange={(e) =>
                    setFormState((p) => ({
                      ...p,
                      min_source_types: Math.max(1, Number(e.target.value) || 2),
                    }))
                  }
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rule-min-events">Mínimo de eventos totales</Label>
                <Input
                  id="rule-min-events"
                  type="number"
                  min={1}
                  value={formState.min_events}
                  onChange={(e) =>
                    setFormState((p) => ({
                      ...p,
                      min_events: Math.max(1, Number(e.target.value) || 2),
                    }))
                  }
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rule-sev">Severidad base</Label>
                <Select
                  id="rule-sev"
                  value={formState.base_severity}
                  onChange={(e) =>
                    setFormState((p) => ({ ...p, base_severity: e.target.value as Severity }))
                  }
                >
                  {SEVERITIES.map((s) => (
                    <option key={s} value={s}>
                      {SEVERITY_LABELS[s]}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="rule-score">Score base (0–100)</Label>
                  <Input
                    id="rule-score"
                    type="number"
                    min={0}
                    max={100}
                    value={formState.base_score}
                    onChange={(e) =>
                      setFormState((p) => ({
                        ...p,
                        base_score: Math.min(100, Math.max(0, Number(e.target.value) || 0)),
                      }))
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="rule-supp">Supresión (min)</Label>
                  <Input
                    id="rule-supp"
                    type="number"
                    min={0}
                    value={formState.suppression_minutes}
                    onChange={(e) =>
                      setFormState((p) => ({
                        ...p,
                        suppression_minutes: Math.max(0, Number(e.target.value) || 0),
                      }))
                    }
                  />
                </div>
              </div>
            </div>

            {/* Required Source Types */}
            <div className="space-y-2">
              <Label>Tipos de fuente obligatorios (opcional)</Label>
              <div className="flex flex-wrap gap-2">
                {SOURCE_TYPES.map((st) => {
                  const selected = formState.required_source_types.includes(st);
                  return (
                    <button
                      key={st}
                      type="button"
                      onClick={() => toggleRequiredSource(st)}
                      className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                        selected
                          ? "border-cyan-500 bg-cyan-950/60 text-cyan-300"
                          : "border-slate-800 bg-slate-950 text-slate-400 hover:border-slate-700"
                      }`}
                    >
                      {SOURCE_TYPE_LABELS[st]}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Dynamic Conditions Builder */}
            <div className="space-y-2.5 border-t border-slate-800 pt-3">
              <div className="flex items-center justify-between">
                <Label>Condiciones específicas por fuente y evento</Label>
                <Button type="button" variant="outline" size="sm" onClick={addCondition}>
                  <Plus className="h-3.5 w-3.5" />
                  Añadir condición
                </Button>
              </div>

              {formState.conditions.length === 0 ? (
                <p className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-400">
                  Sin condiciones granulares (evaluará únicamente cantidad de fuentes y eventos).
                </p>
              ) : (
                <div className="space-y-3">
                  {formState.conditions.map((cond, idx) => (
                    <div
                      key={idx}
                      className="space-y-2.5 rounded-lg border border-slate-800 bg-slate-950/70 p-3"
                    >
                      <div className="flex flex-wrap items-end gap-3">
                        <div className="w-48 space-y-1">
                          <Label>Fuente</Label>
                          <Select
                            value={cond.source_type}
                            onChange={(e) => updateCondition(idx, { source_type: e.target.value })}
                          >
                            {SOURCE_TYPES.map((st) => (
                              <option key={st} value={st}>
                                {SOURCE_TYPE_LABELS[st]}
                              </option>
                            ))}
                          </Select>
                        </div>

                        <div className="w-32 space-y-1">
                          <Label>Conteo mín.</Label>
                          <Input
                            type="number"
                            min={1}
                            value={cond.min_count}
                            onChange={(e) =>
                              updateCondition(idx, {
                                min_count: Math.max(1, Number(e.target.value) || 1),
                              })
                            }
                          />
                        </div>

                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          className="ml-auto text-rose-400"
                          onClick={() => removeCondition(idx)}
                        >
                          <X className="h-3.5 w-3.5" />
                          Quitar
                        </Button>
                      </div>

                      <div className="space-y-1">
                        <Label>Tipos de evento admitidos en esta condición</Label>
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {EVENT_TYPES.map((et) => {
                            const active = cond.event_types.includes(et);
                            return (
                              <button
                                key={et}
                                type="button"
                                onClick={() => toggleConditionEventType(idx, et)}
                                className={`rounded border px-2 py-0.5 text-[11px] transition ${
                                  active
                                    ? "border-cyan-500/80 bg-cyan-950/70 text-cyan-200"
                                    : "border-slate-800 bg-slate-900 text-slate-400 hover:border-slate-700"
                                }`}
                              >
                                {EVENT_TYPE_LABELS[et]}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>
              Cancelar
            </Button>
            <Button onClick={() => saveMutation.mutate()} isLoading={saveMutation.isPending}>
              {editingRule ? "Guardar regla" : "Crear regla"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={ruleToDelete !== null}
        onOpenChange={(open) => !open && setRuleToDelete(null)}
        title="Eliminar regla de correlación"
        description={`¿Confirma la eliminación permanente de la regla "${ruleToDelete?.name ?? ""}"?`}
        confirmLabel="Eliminar regla"
        isLoading={deleteMutation.isPending}
        onConfirm={() => ruleToDelete && deleteMutation.mutate(ruleToDelete.id)}
      />
    </div>
  );
}
