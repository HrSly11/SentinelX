import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save, Settings } from "lucide-react";
import { toast } from "sonner";
import { listConfig, updateConfigKey } from "@/api/platform";
import { usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Surface";
import { Switch } from "@/components/ui/Switch";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime } from "@/lib/format";
import { CONFIG_CATEGORY_LABELS, SEVERITY_LABELS } from "@/lib/labels";
import { SEVERITIES, type ConfigItem } from "@/types/api";

function detectControlType(item: ConfigItem): "boolean" | "number" | "severity" | "list" | "string" {
  if (typeof item.value === "boolean") return "boolean";
  if (typeof item.value === "number") return "number";
  if (Array.isArray(item.value)) return "list";
  if (item.key.endsWith("severity")) return "severity";
  return "string";
}

export function SettingsPage() {
  const { t } = useI18n();
  const canWrite = usePermission("config:write");
  const queryClient = useQueryClient();

  const [drafts, setDrafts] = useState<Record<string, unknown>>({});
  const [savingKey, setSavingKey] = useState<string | null>(null);

  const configQuery = useQuery({
    queryKey: ["config"],
    queryFn: listConfig,
  });

  useEffect(() => {
    if (!configQuery.data) return;
    const initial: Record<string, unknown> = {};
    for (const item of configQuery.data) {
      initial[item.key] = Array.isArray(item.value)
        ? (item.value as unknown[]).map(String).join(", ")
        : item.value;
    }
    setDrafts(initial);
  }, [configQuery.data]);

  const grouped = useMemo(() => {
    const map = new Map<string, ConfigItem[]>();
    for (const item of configQuery.data ?? []) {
      const arr = map.get(item.category) ?? [];
      arr.push(item);
      map.set(item.category, arr);
    }
    return Array.from(map.entries());
  }, [configQuery.data]);

  const updateMutation = useMutation({
    mutationFn: async (item: ConfigItem) => {
      setSavingKey(item.key);
      const rawDraft = drafts[item.key];
      const control = detectControlType(item);
      let normalizedValue: unknown = rawDraft;

      if (control === "boolean") {
        normalizedValue = Boolean(rawDraft);
      } else if (control === "number") {
        const parsed = Number(rawDraft);
        if (Number.isNaN(parsed)) throw new Error("Ingrese un valor numérico válido.");
        normalizedValue = parsed;
      } else if (control === "list") {
        normalizedValue = String(rawDraft ?? "")
          .split(",")
          .map((entry) => entry.trim())
          .filter(Boolean);
      } else {
        normalizedValue = String(rawDraft ?? "");
      }

      return updateConfigKey(item.key, normalizedValue);
    },
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.success(`Parámetro "${updated.key}" guardado.`);
    },
    onError: (err) => toast.error(getErrorMessage(err)),
    onSettled: () => setSavingKey(null),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("settings.title")}
        description={t("settings.description")}
      />

      {configQuery.isLoading ? (
        <TableSkeleton rows={6} />
      ) : configQuery.isError ? (
        <ErrorState error={configQuery.error} onRetry={() => void configQuery.refetch()} />
      ) : (
        <div className="space-y-6">
          {grouped.map(([category, items]) => (
            <Card key={category}>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Settings className="h-4 w-4 text-cyan-400" />
                  {CONFIG_CATEGORY_LABELS[category] ?? category}
                </CardTitle>
                <CardDescription>Categoría: {category}</CardDescription>
              </CardHeader>
              <CardContent className="divide-y divide-slate-800/80">
                {items.map((item) => {
                  const control = detectControlType(item);
                  const draftVal = drafts[item.key];

                  return (
                    <div
                      key={item.key}
                      className="flex flex-col gap-3 py-4 first:pt-0 last:pb-0 lg:flex-row lg:items-center lg:justify-between"
                    >
                      <div className="max-w-xl space-y-0.5">
                        <p className="font-mono text-xs font-semibold text-cyan-300">{item.key}</p>
                        <p className="text-xs text-slate-300">{item.description}</p>
                        <p className="text-[11px] text-slate-500">
                          Actualizado: {formatDateTime(item.updated_at)}
                          {item.updated_by ? ` por ${item.updated_by.full_name}` : ""}
                        </p>
                      </div>

                      <div className="flex items-center gap-3">
                        {control === "boolean" ? (
                          <Switch
                            checked={Boolean(draftVal)}
                            disabled={!canWrite}
                            onCheckedChange={(checked) =>
                              setDrafts((p) => ({ ...p, [item.key]: checked }))
                            }
                          />
                        ) : control === "severity" ? (
                          <div className="w-48">
                            <Select
                              disabled={!canWrite}
                              value={String(draftVal ?? "medium")}
                              onChange={(e) =>
                                setDrafts((p) => ({ ...p, [item.key]: e.target.value }))
                              }
                            >
                              {SEVERITIES.map((s) => (
                                <option key={s} value={s}>
                                  {SEVERITY_LABELS[s]}
                                </option>
                              ))}
                            </Select>
                          </div>
                        ) : control === "number" ? (
                          <Input
                            type="number"
                            step="any"
                            disabled={!canWrite}
                            className="w-36 font-mono text-xs"
                            value={String(draftVal ?? "")}
                            onChange={(e) =>
                              setDrafts((p) => ({ ...p, [item.key]: e.target.value }))
                            }
                          />
                        ) : (
                          <Input
                            type={item.is_secret ? "password" : "text"}
                            disabled={!canWrite}
                            placeholder={
                              control === "list" ? "Valores separados por coma..." : undefined
                            }
                            className="w-64 font-mono text-xs"
                            value={String(draftVal ?? "")}
                            onChange={(e) =>
                              setDrafts((p) => ({ ...p, [item.key]: e.target.value }))
                            }
                          />
                        )}

                        {canWrite && (
                          <Button
                            size="sm"
                            variant="secondary"
                            isLoading={savingKey === item.key}
                            onClick={() => updateMutation.mutate(item)}
                          >
                            <Save className="h-3.5 w-3.5" />
                            Guardar
                          </Button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
