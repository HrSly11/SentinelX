import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Edit3, KeyRound, Lock, Plus, Save, Trash2 } from "lucide-react";
import { toast } from "sonner";
import {
  createRole,
  deleteRole,
  listPermissions,
  listRoles,
  setRolePermissions,
  updateRole,
} from "@/api/users";
import { usePermission } from "@/auth/AuthContext";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { PageHeader } from "@/components/common/PageHeader";
import { ErrorState, TableSkeleton } from "@/components/common/States";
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
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Surface";
import { Textarea } from "@/components/ui/Textarea";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { PERMISSION_MODULE_LABELS } from "@/lib/labels";
import type { Permission, Role } from "@/types/api";

export function RolesPage() {
  const { t } = useI18n();
  const canWrite = usePermission("roles:write");
  const queryClient = useQueryClient();

  const [selectedRoleId, setSelectedRoleId] = useState<number | null>(null);
  const [checkedPermIds, setCheckedPermIds] = useState<number[]>([]);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingRole, setEditingRole] = useState<Role | null>(null);
  const [roleName, setRoleName] = useState("");
  const [roleDisplay, setRoleDisplay] = useState("");
  const [roleDesc, setRoleDesc] = useState("");
  const [roleToDelete, setRoleToDelete] = useState<Role | null>(null);

  const rolesQuery = useQuery({
    queryKey: ["roles"],
    queryFn: listRoles,
  });

  const permissionsQuery = useQuery({
    queryKey: ["permissions"],
    queryFn: listPermissions,
  });

  const selectedRole = useMemo(
    () => (rolesQuery.data ?? []).find((r) => r.id === selectedRoleId) ?? rolesQuery.data?.[0] ?? null,
    [rolesQuery.data, selectedRoleId]
  );

  useEffect(() => {
    if (selectedRole) {
      setSelectedRoleId(selectedRole.id);
      setCheckedPermIds(selectedRole.permissions.map((p) => p.id));
    }
  }, [selectedRole]);

  const groupedPermissions = useMemo(() => {
    const groups = new Map<string, Permission[]>();
    for (const perm of permissionsQuery.data ?? []) {
      const list = groups.get(perm.module) ?? [];
      list.push(perm);
      groups.set(perm.module, list);
    }
    return Array.from(groups.entries());
  }, [permissionsQuery.data]);

  const saveRoleMutation = useMutation({
    mutationFn: async () => {
      if (!roleName.trim() || !roleDisplay.trim()) {
        throw new Error("Complete el identificador técnico y el nombre visible del rol.");
      }
      const payload = {
        name: roleName.trim(),
        display_name: roleDisplay.trim(),
        description: roleDesc.trim(),
      };
      if (editingRole) {
        return updateRole(editingRole.id, payload);
      }
      return createRole(payload);
    },
    onSuccess: (saved) => {
      setDialogOpen(false);
      setSelectedRoleId(saved.id);
      void queryClient.invalidateQueries({ queryKey: ["roles"] });
      toast.success(editingRole ? "Rol actualizado." : "Rol creado correctamente.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const savePermissionsMutation = useMutation({
    mutationFn: () => setRolePermissions(selectedRole!.id, checkedPermIds),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["roles"] });
      toast.success("Matriz de permisos actualizada.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteRole(id),
    onSuccess: () => {
      setRoleToDelete(null);
      setSelectedRoleId(null);
      void queryClient.invalidateQueries({ queryKey: ["roles"] });
      toast.success("Rol personalizado eliminado.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const togglePerm = (id: number) => {
    setCheckedPermIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const isAdminSystemRole = selectedRole?.is_system && selectedRole.name === "admin";

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("roles.title")}
        description={t("roles.description")}
        actions={
          canWrite ? (
            <Button
              onClick={() => {
                setEditingRole(null);
                setRoleName("");
                setRoleDisplay("");
                setRoleDesc("");
                setDialogOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Crear rol personalizado
            </Button>
          ) : undefined
        }
      />

      {rolesQuery.isLoading || permissionsQuery.isLoading ? (
        <TableSkeleton rows={6} />
      ) : rolesQuery.isError ? (
        <ErrorState error={rolesQuery.error} onRetry={() => void rolesQuery.refetch()} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Roles List */}
          <div className="space-y-3">
            {rolesQuery.data?.map((role) => {
              const active = selectedRole?.id === role.id;
              return (
                <div
                  key={role.id}
                  onClick={() => setSelectedRoleId(role.id)}
                  className={`cursor-pointer rounded-xl border p-4 transition ${
                    active
                      ? "border-cyan-500 bg-slate-900 shadow-lg"
                      : "border-slate-800 bg-slate-900/60 hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="text-sm font-semibold text-slate-100">
                          {role.display_name}
                        </h3>
                        {role.is_system && (
                          <Badge className="border-amber-800/60 bg-amber-950/40 text-[10px] text-amber-300">
                            <Lock className="h-2.5 w-2.5" />
                            Sistema
                          </Badge>
                        )}
                      </div>
                      <p className="font-mono text-[11px] text-slate-400">{role.name}</p>
                    </div>
                    <Badge className="font-mono text-[11px]">{role.user_count} usuarios</Badge>
                  </div>
                  <p className="mt-2 text-xs text-slate-400">{role.description}</p>

                  {canWrite && !role.is_system && (
                    <div className="mt-3 flex justify-end gap-1 border-t border-slate-800/80 pt-2">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingRole(role);
                          setRoleName(role.name);
                          setRoleDisplay(role.display_name);
                          setRoleDesc(role.description);
                          setDialogOpen(true);
                        }}
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        Editar
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={role.user_count > 0}
                        title={
                          role.user_count > 0
                            ? "No puede eliminar un rol con usuarios asignados"
                            : "Eliminar rol"
                        }
                        onClick={(e) => {
                          e.stopPropagation();
                          setRoleToDelete(role);
                        }}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-rose-400" />
                      </Button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Interactive Permission Matrix */}
          <Card className="lg:col-span-2">
            {selectedRole && (
              <>
                <CardHeader className="flex flex-col gap-3 border-b border-slate-800 pb-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <CardTitle className="flex items-center gap-2">
                      <KeyRound className="h-4 w-4 text-cyan-400" />
                      Permisos de {selectedRole.display_name} ({checkedPermIds.length})
                    </CardTitle>
                    <CardDescription>
                      {isAdminSystemRole
                        ? "El rol Administrador posee todos los privilegios del sistema de manera irrevocable."
                        : "Marque o desmarque los permisos por módulo y guarde los cambios."}
                    </CardDescription>
                  </div>
                  {canWrite && !isAdminSystemRole && (
                    <Button
                      size="sm"
                      onClick={() => savePermissionsMutation.mutate()}
                      isLoading={savePermissionsMutation.isPending}
                    >
                      <Save className="h-4 w-4" />
                      Guardar permisos
                    </Button>
                  )}
                </CardHeader>

                <CardContent className="space-y-4 pt-4">
                  {groupedPermissions.map(([moduleKey, perms]) => (
                    <div
                      key={moduleKey}
                      className="rounded-lg border border-slate-800 bg-slate-950/60 p-3.5"
                    >
                      <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-cyan-300">
                        {PERMISSION_MODULE_LABELS[moduleKey] ?? moduleKey}
                      </h4>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {perms.map((perm) => {
                          const checked = isAdminSystemRole || checkedPermIds.includes(perm.id);
                          return (
                            <label
                              key={perm.id}
                              className="flex cursor-pointer items-start gap-2.5 rounded-md border border-slate-800/80 bg-slate-900/70 p-2.5 text-xs"
                            >
                              <input
                                type="checkbox"
                                className="mt-0.5"
                                checked={checked}
                                disabled={!canWrite || Boolean(isAdminSystemRole)}
                                onChange={() => togglePerm(perm.id)}
                              />
                              <div>
                                <p className="font-mono font-semibold text-slate-200">
                                  {perm.code}
                                </p>
                                <p className="text-[11px] text-slate-400">{perm.description}</p>
                              </div>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </CardContent>
              </>
            )}
          </Card>
        </div>
      )}

      {/* Role Create/Edit Modal */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{editingRole ? "Editar rol" : "Crear rol personalizado"}</DialogTitle>
            <DialogDescription>
              Tras crear el rol podrá asignarle permisos específicos en la matriz.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="r-name">Identificador técnico (slug)</Label>
              <Input
                id="r-name"
                className="font-mono text-xs"
                placeholder="ej. tier2_responder"
                disabled={Boolean(editingRole?.is_system)}
                value={roleName}
                onChange={(e) => setRoleName(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="r-disp">Nombre visible</Label>
              <Input
                id="r-disp"
                placeholder="ej. Analista Nivel 2"
                value={roleDisplay}
                onChange={(e) => setRoleDisplay(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="r-desc">Descripción</Label>
              <Textarea
                id="r-desc"
                rows={2}
                value={roleDesc}
                onChange={(e) => setRoleDesc(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>
              Cancelar
            </Button>
            <Button onClick={() => saveRoleMutation.mutate()} isLoading={saveRoleMutation.isPending}>
              Guardar rol
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={roleToDelete !== null}
        onOpenChange={(open) => !open && setRoleToDelete(null)}
        title="Eliminar rol personalizado"
        description={`¿Desea eliminar el rol "${roleToDelete?.display_name ?? ""}"?`}
        confirmLabel="Eliminar rol"
        isLoading={deleteMutation.isPending}
        onConfirm={() => roleToDelete && deleteMutation.mutate(roleToDelete.id)}
      />
    </div>
  );
}
