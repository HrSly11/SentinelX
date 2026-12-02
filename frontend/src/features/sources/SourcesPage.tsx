import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Copy,
  Database,
  Edit3,
  KeyRound,
  PlugZap,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import {
  createSource,
  deleteSource,
  listSources,
  rotateSourceKey,
  testSourceConnection,
  updateSource,
} from "@/api/sources";
import { usePermission } from "@/auth/AuthContext";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import {
  ConnectionStatusBadge,
  OperationalStatusBadge,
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
import { Textarea } from "@/components/ui/Textarea";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { formatNumber, formatRelativeTime } from "@/lib/format";
import {
  INTEGRATION_TYPE_LABELS,
  OPERATIONAL_STATUS_LABELS,
  SOURCE_TYPE_LABELS,
} from "@/lib/labels";
import {
  INTEGRATION_TYPES,
  OPERATIONAL_STATUSES,
  SOURCE_TYPES,
  type OperationalStatus,
  type Source,
  type SourceType,
  type SourceWithKey,
} from "@/types/api";

const sourceSchema = z.object({
  name: z.string().trim().min(2, "Ingrese un nombre descriptivo para la fuente."),
  source_type: z.enum(SOURCE_TYPES),
  integration_type: z.enum(INTEGRATION_TYPES),
  vendor: z.string().optional(),
  description: z.string().optional(),
  operational_status: z.enum(OPERATIONAL_STATUSES),
  config_json: z.string().refine(
    (val) => {
      if (!val.trim()) return true;
      try {
        const parsed = JSON.parse(val);
        return parsed !== null && typeof parsed === "object" && !Array.isArray(parsed);
      } catch {
        return false;
      }
    },
    { message: "La configuración debe ser un objeto JSON válido (ej. {})." }
  ),
});

type SourceFormValues = z.infer<typeof sourceSchema>;

export function SourcesPage() {
  const { t } = useI18n();
  const canWrite = usePermission("sources:write");
  const queryClient = useQueryClient();

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [sourceTypeFilter, setSourceTypeFilter] = useState<SourceType | "">("");
  const [statusFilter, setStatusFilter] = useState<OperationalStatus | "">("");

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingSource, setEditingSource] = useState<Source | null>(null);
  const [createdKeyModal, setCreatedKeyModal] = useState<SourceWithKey | null>(null);
  const [copied, setCopied] = useState(false);
  const [sourceToRotate, setSourceToRotate] = useState<Source | null>(null);
  const [sourceToDelete, setSourceToDelete] = useState<Source | null>(null);
  const [testingId, setTestingId] = useState<number | null>(null);

  const sourcesQuery = useQuery({
    queryKey: ["sources", { page, pageSize, search, sourceTypeFilter, statusFilter }],
    queryFn: () =>
      listSources({
        page,
        page_size: pageSize,
        search: search || undefined,
        source_type: sourceTypeFilter || undefined,
        operational_status: statusFilter || undefined,
      }),
  });

  const form = useForm<SourceFormValues>({
    resolver: zodResolver(sourceSchema),
    defaultValues: {
      name: "",
      source_type: "vpn",
      integration_type: "webhook",
      vendor: "",
      description: "",
      operational_status: "active",
      config_json: "{}",
    },
  });

  const openCreateModal = () => {
    setEditingSource(null);
    form.reset({
      name: "",
      source_type: "vpn",
      integration_type: "webhook",
      vendor: "",
      description: "",
      operational_status: "active",
      config_json: "{}",
    });
    setDialogOpen(true);
  };

  const openEditModal = (src: Source) => {
    setEditingSource(src);
    form.reset({
      name: src.name,
      source_type: src.source_type,
      integration_type: src.integration_type,
      vendor: src.vendor ?? "",
      description: src.description ?? "",
      operational_status: src.operational_status,
      config_json: JSON.stringify(src.config ?? {}, null, 2),
    });
    setDialogOpen(true);
  };

  const saveMutation = useMutation({
    mutationFn: async (values: SourceFormValues) => {
      const parsedConfig = values.config_json.trim()
        ? (JSON.parse(values.config_json) as Record<string, unknown>)
        : {};
      const payload = {
        name: values.name,
        source_type: values.source_type,
        integration_type: values.integration_type,
        vendor: values.vendor?.trim() || null,
        description: values.description?.trim() || null,
        operational_status: values.operational_status,
        config: parsedConfig,
      };
      if (editingSource) {
        return updateSource(editingSource.id, payload);
      }
      return createSource(payload);
    },
    onSuccess: (res) => {
      setDialogOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["sources"] });
      if ("ingest_key" in res && typeof res.ingest_key === "string" && res.ingest_key) {
        setCreatedKeyModal(res as SourceWithKey);
        setCopied(false);
        toast.success("Fuente registrada. Copie la clave de ingesta ahora.");
      } else {
        toast.success("Fuente actualizada correctamente.");
      }
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const rotateKeyMutation = useMutation({
    mutationFn: (id: number) => rotateSourceKey(id),
    onSuccess: (res) => {
      setSourceToRotate(null);
      setCreatedKeyModal(res);
      setCopied(false);
      void queryClient.invalidateQueries({ queryKey: ["sources"] });
      toast.success("Clave de ingesta rotada exitosamente.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const testMutation = useMutation({
    mutationFn: async (id: number) => {
      setTestingId(id);
      return testSourceConnection(id);
    },
    onSuccess: (res) => {
      void queryClient.invalidateQueries({ queryKey: ["sources"] });
      if (res.status === "connected") {
        toast.success(`Conexión verificada: ${res.message}`);
      } else {
        toast.warning(`Estado ${res.status}: ${res.message}`);
      }
    },
    onError: (err) => toast.error(getErrorMessage(err)),
    onSettled: () => setTestingId(null),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteSource(id),
    onSuccess: () => {
      setSourceToDelete(null);
      void queryClient.invalidateQueries({ queryKey: ["sources"] });
      toast.success("Fuente eliminada.");
    },
    onError: (err) =>
      toast.error(
        getErrorMessage(
          err,
          "No es posible eliminar una fuente que ya posee eventos históricos asociados."
        )
      ),
  });

  const copyKey = async () => {
    if (!createdKeyModal) return;
    await navigator.clipboard.writeText(createdKeyModal.ingest_key);
    setCopied(true);
    toast.success("Clave copiada al portapapeles.");
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("sources.title")}
        description={t("sources.description")}
        actions={
          canWrite ? (
            <Button onClick={openCreateModal}>
              <Plus className="h-4 w-4" />
              Registrar fuente
            </Button>
          ) : undefined
        }
      />

      {/* Filters */}
      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input
              placeholder="Buscar por nombre o fabricante..."
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <Select
            aria-label="Filtrar por tipo de fuente"
            value={sourceTypeFilter}
            onChange={(e) => {
              setSourceTypeFilter(e.target.value as SourceType | "");
              setPage(1);
            }}
          >
            <option value="">Todos los tipos de fuente</option>
            {SOURCE_TYPES.map((t) => (
              <option key={t} value={t}>
                {SOURCE_TYPE_LABELS[t]}
              </option>
            ))}
          </Select>

          <Select
            aria-label="Filtrar por estado operativo"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value as OperationalStatus | "");
              setPage(1);
            }}
          >
            <option value="">Todos los estados operativos</option>
            {OPERATIONAL_STATUSES.map((s) => (
              <option key={s} value={s}>
                {OPERATIONAL_STATUS_LABELS[s]}
              </option>
            ))}
          </Select>
        </div>
      </Card>

      {/* Sources table */}
      <Card>
        {sourcesQuery.isLoading ? (
          <TableSkeleton rows={5} />
        ) : sourcesQuery.isError ? (
          <div className="p-4">
            <ErrorState error={sourcesQuery.error} onRetry={() => void sourcesQuery.refetch()} />
          </div>
        ) : (sourcesQuery.data?.items ?? []).length === 0 ? (
          <EmptyState
            icon={<Database className="h-5 w-5" />}
            title="No se encontraron fuentes registradas"
            description="Agregue una fuente VPN, EDR, Firewall o Active Directory para iniciar la ingesta normalizada."
          />
        ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Fuente</TableHead>
                  <TableHead>Tipo / Integración</TableHead>
                  <TableHead>Estado operativo</TableHead>
                  <TableHead>Conexión</TableHead>
                  <TableHead>Prefijo clave</TableHead>
                  <TableHead>Eventos (total / 24h)</TableHead>
                  <TableHead>Última sincronización</TableHead>
                  {canWrite && <TableHead className="text-right">Acciones</TableHead>}
                </TableRow>
              </TableHeader>
              <TableBody>
                {sourcesQuery.data?.items.map((src) => (
                  <TableRow key={src.id}>
                    <TableCell>
                      <div className="font-medium text-slate-100">{src.name}</div>
                      <div className="text-xs text-slate-400">
                        {src.vendor || "Fabricante genérico"}
                        {src.description ? ` · ${src.description}` : ""}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-col gap-1">
                        <Badge className="w-fit text-[11px]">
                          {SOURCE_TYPE_LABELS[src.source_type]}
                        </Badge>
                        <span className="text-[11px] text-slate-400">
                          {INTEGRATION_TYPE_LABELS[src.integration_type]}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell>
                      <OperationalStatusBadge status={src.operational_status} />
                    </TableCell>
                    <TableCell>
                      <ConnectionStatusBadge status={src.connection_status} />
                    </TableCell>
                    <TableCell className="font-mono text-xs text-slate-300">
                      {src.ingest_key_prefix ? `${src.ingest_key_prefix}••••` : "—"}
                    </TableCell>
                    <TableCell className="font-mono text-xs">
                      <span className="text-slate-100">{formatNumber(src.events_count)}</span>{" "}
                      <span className="text-slate-500">
                        / {formatNumber(src.events_last_24h)} (24h)
                      </span>
                    </TableCell>
                    <TableCell className="text-xs text-slate-400">
                      {formatRelativeTime(src.last_sync_at, "Sin eventos aún")}
                    </TableCell>
                    {canWrite && (
                      <TableCell className="text-right">
                        <div className="inline-flex items-center gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            title="Probar conexión"
                            isLoading={testingId === src.id}
                            onClick={() => testMutation.mutate(src.id)}
                          >
                            <PlugZap className="h-3.5 w-3.5 text-cyan-400" />
                            Probar
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Rotar clave de ingesta"
                            onClick={() => setSourceToRotate(src)}
                          >
                            <KeyRound className="h-3.5 w-3.5 text-amber-400" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Editar fuente"
                            onClick={() => openEditModal(src)}
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="Eliminar fuente"
                            onClick={() => setSourceToDelete(src)}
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
            <Pagination
              page={sourcesQuery.data?.page ?? page}
              pageSize={sourcesQuery.data?.page_size ?? pageSize}
              total={sourcesQuery.data?.total ?? 0}
              pages={sourcesQuery.data?.pages ?? 1}
              onPageChange={setPage}
              onPageSizeChange={(sz) => {
                setPageSize(sz);
                setPage(1);
              }}
            />
          </>
        )}
      </Card>

      {/* Create / Edit Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>
              {editingSource ? `Editar fuente: ${editingSource.name}` : "Registrar nueva fuente"}
            </DialogTitle>
            <DialogDescription>
              Configure el tipo de sensor para aplicar el normalizador correspondiente durante la
              ingesta.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={form.handleSubmit((vals) => saveMutation.mutate(vals))} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="src-name">Nombre único</Label>
                <Input id="src-name" placeholder="ej. Firewall Perimetral Sede Central" {...form.register("name")} />
                {form.formState.errors.name && (
                  <p className="text-xs text-rose-400">{form.formState.errors.name.message}</p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="src-type">Tipo de fuente</Label>
                <Select id="src-type" {...form.register("source_type")}>
                  {SOURCE_TYPES.map((st) => (
                    <option key={st} value={st}>
                      {SOURCE_TYPE_LABELS[st]}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="src-integration">Tipo de integración</Label>
                <Select id="src-integration" {...form.register("integration_type")}>
                  {INTEGRATION_TYPES.map((it) => (
                    <option key={it} value={it}>
                      {INTEGRATION_TYPE_LABELS[it]}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="src-vendor">Fabricante / Producto</Label>
                <Input id="src-vendor" placeholder="ej. Fortinet, CrowdStrike, Microsoft" {...form.register("vendor")} />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="src-status">Estado operativo</Label>
                <Select id="src-status" {...form.register("operational_status")}>
                  {OPERATIONAL_STATUSES.map((os) => (
                    <option key={os} value={os}>
                      {OPERATIONAL_STATUS_LABELS[os]}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="src-desc">Descripción</Label>
                <Input id="src-desc" placeholder="Alcance y ubicación de la fuente" {...form.register("description")} />
              </div>

              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="src-config">Metadatos de configuración (JSON sin secretos)</Label>
                <Textarea
                  id="src-config"
                  className="font-mono text-xs"
                  rows={3}
                  {...form.register("config_json")}
                />
                {form.formState.errors.config_json && (
                  <p className="text-xs text-rose-400">
                    {form.formState.errors.config_json.message}
                  </p>
                )}
              </div>
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                Cancelar
              </Button>
              <Button type="submit" isLoading={saveMutation.isPending}>
                {editingSource ? "Guardar cambios" : "Crear fuente y generar clave"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* One-time Ingest Key Modal */}
      <Dialog open={createdKeyModal !== null} onOpenChange={(open) => !open && setCreatedKeyModal(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Clave de ingesta generada (visible una sola vez)</DialogTitle>
            <DialogDescription>
              Almacene esta clave de forma segura. En la base de datos solo se conserva su hash; no
              podrá volver a visualizarse.
            </DialogDescription>
          </DialogHeader>

          {createdKeyModal && (
            <div className="space-y-4">
              <div className="rounded-lg border border-amber-800/70 bg-amber-950/30 p-3 text-xs text-amber-200">
                Fuente: <strong>{createdKeyModal.name}</strong> (ID #{createdKeyModal.id})
              </div>

              <div className="space-y-1.5">
                <Label>Header X-Ingest-Key</Label>
                <div className="flex items-center gap-2">
                  <Input
                    readOnly
                    value={createdKeyModal.ingest_key}
                    className="font-mono text-xs text-cyan-300"
                  />
                  <Button type="button" variant="secondary" onClick={() => void copyKey()}>
                    {copied ? <Check className="h-4 w-4 text-emerald-400" /> : <Copy className="h-4 w-4" />}
                    {copied ? "Copiada" : "Copiar"}
                  </Button>
                </div>
              </div>

              <div className="space-y-1">
                <Label>Ejemplo de envío HTTP</Label>
                <pre className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] text-slate-300">
                  {`POST /api/v1/ingest/${createdKeyModal.id}\nX-Ingest-Key: ${createdKeyModal.ingest_key}\nContent-Type: application/json`}
                </pre>
              </div>
            </div>
          )}

          <DialogFooter>
            <Button onClick={() => setCreatedKeyModal(null)}>Entendido, ya copié la clave</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Rotate Key Confirm */}
      <ConfirmDialog
        open={sourceToRotate !== null}
        onOpenChange={(open) => !open && setSourceToRotate(null)}
        title="Rotar clave de ingesta"
        description={`Se invalidará inmediatamente la clave actual de "${sourceToRotate?.name ?? ""}" y se emitirá una nueva clave única.`}
        confirmLabel="Rotar clave"
        isLoading={rotateKeyMutation.isPending}
        onConfirm={() => sourceToRotate && rotateKeyMutation.mutate(sourceToRotate.id)}
      />

      {/* Delete Source Confirm */}
      <ConfirmDialog
        open={sourceToDelete !== null}
        onOpenChange={(open) => !open && setSourceToDelete(null)}
        title="Eliminar fuente de seguridad"
        description={`¿Desea eliminar la fuente "${sourceToDelete?.name ?? ""}"? Las fuentes con eventos históricos asociados están protegidas contra borrado.`}
        confirmLabel="Eliminar fuente"
        isLoading={deleteMutation.isPending}
        onConfirm={() => sourceToDelete && deleteMutation.mutate(sourceToDelete.id)}
      />
    </div>
  );
}
