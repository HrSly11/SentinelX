import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Edit3, Plus, Search, Sliders, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { createIoc, deleteIoc, listIocs, updateIoc } from "@/api/platform";
import { usePermission } from "@/auth/AuthContext";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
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
import { formatDateTime } from "@/lib/format";
import { IOC_TYPE_LABELS, SEVERITY_LABELS } from "@/lib/labels";
import {
  IOC_TYPES,
  SEVERITIES,
  type Ioc,
  type IocType,
  type IocUpsertRequest,
  type Severity,
} from "@/types/api";

const INITIAL_IOC: IocUpsertRequest = {
  ioc_type: "ip",
  value: "",
  severity: "high",
  source: "",
  description: "",
  is_active: true,
};

export function IocsPage() {
  const { t } = useI18n();
  const canWrite = usePermission("iocs:write");
  const queryClient = useQueryClient();

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [iocType, setIocType] = useState<IocType | "">("");
  const [activeFilter, setActiveFilter] = useState<"" | "true" | "false">("");

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingIoc, setEditingIoc] = useState<Ioc | null>(null);
  const [formState, setFormState] = useState<IocUpsertRequest>(INITIAL_IOC);
  const [iocToDelete, setIocToDelete] = useState<Ioc | null>(null);

  const iocsQuery = useQuery({
    queryKey: ["iocs", { page, pageSize, search, iocType, activeFilter }],
    queryFn: () =>
      listIocs({
        page,
        page_size: pageSize,
        search: search || undefined,
        ioc_type: iocType || undefined,
        is_active: activeFilter === "" ? undefined : activeFilter === "true",
      }),
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!formState.value.trim()) {
        throw new Error("El valor del indicador es obligatorio.");
      }
      const payload: IocUpsertRequest = {
        ...formState,
        value: formState.value.trim(),
        source: formState.source?.trim() || null,
        description: formState.description?.trim() || null,
      };
      if (editingIoc) {
        return updateIoc(editingIoc.id, payload);
      }
      return createIoc(payload);
    },
    onSuccess: () => {
      setDialogOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["iocs"] });
      toast.success(editingIoc ? "Indicador actualizado." : "Indicador IoC registrado.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteIoc(id),
    onSuccess: () => {
      setIocToDelete(null);
      void queryClient.invalidateQueries({ queryKey: ["iocs"] });
      toast.success("Indicador eliminado.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const openCreate = () => {
    setEditingIoc(null);
    setFormState(INITIAL_IOC);
    setDialogOpen(true);
  };

  const openEdit = (ioc: Ioc) => {
    setEditingIoc(ioc);
    setFormState({
      ioc_type: ioc.ioc_type,
      value: ioc.value,
      severity: ioc.severity,
      source: ioc.source ?? "",
      description: ioc.description ?? "",
      is_active: ioc.is_active,
    });
    setDialogOpen(true);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("iocs.title")}
        description={t("iocs.description")}
        actions={
          canWrite ? (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Agregar indicador
            </Button>
          ) : undefined
        }
      />

      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input
              placeholder="Buscar IP, dominio, hash o usuario..."
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <Select
            aria-label="Tipo de indicador"
            value={iocType}
            onChange={(e) => {
              setIocType(e.target.value as IocType | "");
              setPage(1);
            }}
          >
            <option value="">Todos los tipos de IoC</option>
            {IOC_TYPES.map((t) => (
              <option key={t} value={t}>
                {IOC_TYPE_LABELS[t]}
              </option>
            ))}
          </Select>

          <Select
            aria-label="Estado del indicador"
            value={activeFilter}
            onChange={(e) => {
              setActiveFilter(e.target.value as "" | "true" | "false");
              setPage(1);
            }}
          >
            <option value="">Todos los estados</option>
            <option value="true">Solo activos</option>
            <option value="false">Solo inactivos</option>
          </Select>
        </div>
      </Card>

      <Card>
        {iocsQuery.isLoading ? (
          <TableSkeleton rows={6} />
        ) : iocsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={iocsQuery.error} onRetry={() => void iocsQuery.refetch()} />
          </div>
        ) : (iocsQuery.data?.items ?? []).length === 0 ? (
          <EmptyState
            icon={<Sliders className="h-5 w-5" />}
            title="No se encontraron indicadores en el catálogo"
          />
        ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Tipo</TableHead>
                  <TableHead>Valor del indicador</TableHead>
                  <TableHead>Severidad</TableHead>
                  <TableHead>Fuente de inteligencia</TableHead>
                  <TableHead>Descripción</TableHead>
                  <TableHead>Estado</TableHead>
                  <TableHead>Registrado</TableHead>
                  {canWrite && <TableHead className="text-right">Acciones</TableHead>}
                </TableRow>
              </TableHeader>
              <TableBody>
                {iocsQuery.data?.items.map((ioc) => (
                  <TableRow key={ioc.id}>
                    <TableCell>
                      <Badge>{IOC_TYPE_LABELS[ioc.ioc_type]}</Badge>
                    </TableCell>
                    <TableCell className="font-mono text-xs font-semibold text-cyan-300">
                      {ioc.value}
                    </TableCell>
                    <TableCell>
                      <SeverityBadge severity={ioc.severity} />
                    </TableCell>
                    <TableCell className="text-xs text-slate-300">{ioc.source || "Interna"}</TableCell>
                    <TableCell className="max-w-xs truncate text-xs text-slate-400">
                      {ioc.description || "—"}
                    </TableCell>
                    <TableCell>
                      <Badge
                        className={
                          ioc.is_active
                            ? "border-emerald-800/70 bg-emerald-950/60 text-emerald-300"
                            : "border-slate-700 bg-slate-800 text-slate-400"
                        }
                      >
                        {ioc.is_active ? "Activo" : "Inactivo"}
                      </Badge>
                    </TableCell>
                    <TableCell className="font-mono text-xs text-slate-400">
                      {formatDateTime(ioc.created_at)}
                    </TableCell>
                    {canWrite && (
                      <TableCell className="text-right">
                        <div className="inline-flex items-center gap-1">
                          <Button variant="ghost" size="icon" onClick={() => openEdit(ioc)}>
                            <Edit3 className="h-3.5 w-3.5" />
                          </Button>
                          <Button variant="ghost" size="icon" onClick={() => setIocToDelete(ioc)}>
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
              page={iocsQuery.data?.page ?? page}
              pageSize={iocsQuery.data?.page_size ?? pageSize}
              total={iocsQuery.data?.total ?? 0}
              pages={iocsQuery.data?.pages ?? 1}
              onPageChange={setPage}
              onPageSizeChange={(sz) => {
                setPageSize(sz);
                setPage(1);
              }}
            />
          </>
        )}
      </Card>

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editingIoc ? "Editar indicador IoC" : "Agregar indicador IoC"}</DialogTitle>
            <DialogDescription>
              Los eventos entrantes que coincidan con indicadores activos marcarán{" "}
              <code className="font-mono">ioc_match = true</code>.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="ioc-type">Tipo de indicador</Label>
                <Select
                  id="ioc-type"
                  value={formState.ioc_type}
                  onChange={(e) =>
                    setFormState((p) => ({ ...p, ioc_type: e.target.value as IocType }))
                  }
                >
                  {IOC_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {IOC_TYPE_LABELS[t]}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="ioc-sev">Severidad</Label>
                <Select
                  id="ioc-sev"
                  value={formState.severity}
                  onChange={(e) =>
                    setFormState((p) => ({ ...p, severity: e.target.value as Severity }))
                  }
                >
                  {SEVERITIES.map((s) => (
                    <option key={s} value={s}>
                      {SEVERITY_LABELS[s]}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="ioc-val">Valor exacto</Label>
              <Input
                id="ioc-val"
                className="font-mono text-xs"
                placeholder="ej. 185.220.101.45 o sha256..."
                value={formState.value}
                onChange={(e) => setFormState((p) => ({ ...p, value: e.target.value }))}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="ioc-source">Fuente de amenaza (opcional)</Label>
              <Input
                id="ioc-source"
                placeholder="ej. CERT Nacional, AbuseIPDB, Análisis Forense"
                value={formState.source ?? ""}
                onChange={(e) => setFormState((p) => ({ ...p, source: e.target.value }))}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="ioc-desc">Descripción</Label>
              <Textarea
                id="ioc-desc"
                rows={2}
                value={formState.description ?? ""}
                onChange={(e) => setFormState((p) => ({ ...p, description: e.target.value }))}
              />
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2">
              <Label htmlFor="ioc-active">Indicador activo para detección</Label>
              <Switch
                id="ioc-active"
                checked={formState.is_active}
                onCheckedChange={(checked) => setFormState((p) => ({ ...p, is_active: checked }))}
              />
            </div>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>
              Cancelar
            </Button>
            <Button onClick={() => saveMutation.mutate()} isLoading={saveMutation.isPending}>
              Guardar indicador
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={iocToDelete !== null}
        onOpenChange={(open) => !open && setIocToDelete(null)}
        title="Eliminar indicador de compromiso"
        description={`¿Desea eliminar permanentemente "${iocToDelete?.value ?? ""}" del catálogo?`}
        confirmLabel="Eliminar IoC"
        isLoading={deleteMutation.isPending}
        onConfirm={() => iocToDelete && deleteMutation.mutate(iocToDelete.id)}
      />
    </div>
  );
}
