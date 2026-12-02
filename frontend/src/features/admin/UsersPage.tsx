import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Edit3, KeyRound, Plus, Search, Shield, Users } from "lucide-react";
import { toast } from "sonner";
import {
  createUser,
  listRoles,
  listUsers,
  resetUserPassword,
  setUserRoles,
  setUserStatus,
  updateUser,
} from "@/api/users";
import { useAuth, usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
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
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime } from "@/lib/format";
import { passwordPolicySchema } from "@/lib/validation";
import type { User } from "@/types/api";

const createUserSchema = z.object({
  username: z
    .string()
    .trim()
    .min(3, "Mínimo 3 caracteres.")
    .regex(/^[a-zA-Z0-9._-]+$/, "Solo letras, números, puntos y guiones."),
  full_name: z.string().trim().min(2, "Ingrese el nombre completo."),
  email: z.string().trim().email("Correo electrónico inválido."),
  password: passwordPolicySchema,
  is_active: z.boolean(),
});

type CreateUserFormValues = z.infer<typeof createUserSchema>;

export function UsersPage() {
  const { t } = useI18n();
  const { user: currentUser } = useAuth();
  const canWrite = usePermission("users:write");
  const canReadRoles = usePermission("roles:read");
  const queryClient = useQueryClient();

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [activeFilter, setActiveFilter] = useState<"" | "true" | "false">("");
  const [roleFilter, setRoleFilter] = useState("");

  // Create modal
  const [createOpen, setCreateOpen] = useState(false);
  const [createRoleIds, setCreateRoleIds] = useState<number[]>([]);

  // Edit modal
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [editFullName, setEditFullName] = useState("");
  const [editEmail, setEditEmail] = useState("");

  // Roles modal
  const [rolesUser, setRolesUser] = useState<User | null>(null);
  const [selectedRoleIds, setSelectedRoleIds] = useState<number[]>([]);

  // Password reset modal
  const [pwdUser, setPwdUser] = useState<User | null>(null);
  const [newPassword, setNewPassword] = useState("");

  const rolesQuery = useQuery({
    queryKey: ["roles"],
    queryFn: listRoles,
    enabled: canReadRoles || canWrite,
  });

  const usersQuery = useQuery({
    queryKey: ["users", { page, pageSize, search, activeFilter, roleFilter }],
    queryFn: () =>
      listUsers({
        page,
        page_size: pageSize,
        search: search || undefined,
        is_active: activeFilter === "" ? undefined : activeFilter === "true",
        role: roleFilter || undefined,
      }),
  });

  const createForm = useForm<CreateUserFormValues>({
    resolver: zodResolver(createUserSchema),
    defaultValues: {
      username: "",
      full_name: "",
      email: "",
      password: "",
      is_active: true,
    },
  });

  const createMutation = useMutation({
    mutationFn: (values: CreateUserFormValues) =>
      createUser({
        ...values,
        role_ids: createRoleIds,
      }),
    onSuccess: () => {
      setCreateOpen(false);
      createForm.reset();
      setCreateRoleIds([]);
      void queryClient.invalidateQueries({ queryKey: ["users"] });
      toast.success("Usuario registrado correctamente.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const updateMutation = useMutation({
    mutationFn: () =>
      updateUser(editingUser!.id, {
        full_name: editFullName.trim(),
        email: editEmail.trim(),
      }),
    onSuccess: () => {
      setEditingUser(null);
      void queryClient.invalidateQueries({ queryKey: ["users"] });
      toast.success("Datos del usuario actualizados.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: number; isActive: boolean }) =>
      setUserStatus(id, isActive),
    onSuccess: (u) => {
      void queryClient.invalidateQueries({ queryKey: ["users"] });
      toast.success(`Cuenta @${u.username} ${u.is_active ? "activada" : "desactivada"}.`);
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const rolesMutation = useMutation({
    mutationFn: () => setUserRoles(rolesUser!.id, selectedRoleIds),
    onSuccess: () => {
      setRolesUser(null);
      void queryClient.invalidateQueries({ queryKey: ["users"] });
      void queryClient.invalidateQueries({ queryKey: ["roles"] });
      toast.success("Roles actualizados.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const resetPwdMutation = useMutation({
    mutationFn: async () => {
      const parsed = passwordPolicySchema.safeParse(newPassword);
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? "Contraseña inválida.");
      }
      return resetUserPassword(pwdUser!.id, newPassword);
    },
    onSuccess: () => {
      setPwdUser(null);
      setNewPassword("");
      toast.success("Contraseña restablecida por el administrador.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("users.title")}
        description={t("users.description")}
        actions={
          canWrite ? (
            <Button
              onClick={() => {
                createForm.reset();
                setCreateRoleIds([]);
                setCreateOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Nuevo usuario
            </Button>
          ) : undefined
        }
      />

      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <Input
              placeholder="Buscar por usuario, nombre o correo..."
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <Select
            aria-label="Filtrar por estado"
            value={activeFilter}
            onChange={(e) => {
              setActiveFilter(e.target.value as "" | "true" | "false");
              setPage(1);
            }}
          >
            <option value="">Todos los estados</option>
            <option value="true">Cuentas activas</option>
            <option value="false">Cuentas inactivas</option>
          </Select>

          <Select
            aria-label="Filtrar por rol"
            value={roleFilter}
            onChange={(e) => {
              setRoleFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">Todos los roles</option>
            {rolesQuery.data?.map((r) => (
              <option key={r.id} value={r.name}>
                {r.display_name}
              </option>
            ))}
          </Select>
        </div>
      </Card>

      <Card>
        {usersQuery.isLoading ? (
          <TableSkeleton rows={5} />
        ) : usersQuery.isError ? (
          <div className="p-4">
            <ErrorState error={usersQuery.error} onRetry={() => void usersQuery.refetch()} />
          </div>
        ) : (usersQuery.data?.items ?? []).length === 0 ? (
          <EmptyState icon={<Users className="h-5 w-5" />} title="No se encontraron usuarios" />
        ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Estado</TableHead>
                  <TableHead>Usuario / Nombre</TableHead>
                  <TableHead>Correo electrónico</TableHead>
                  <TableHead>Roles asignados</TableHead>
                  <TableHead>Último acceso</TableHead>
                  {canWrite && <TableHead className="text-right">Acciones</TableHead>}
                </TableRow>
              </TableHeader>
              <TableBody>
                {usersQuery.data?.items.map((u) => {
                  const isSelf = currentUser?.id === u.id;
                  return (
                    <TableRow key={u.id}>
                      <TableCell>
                        <Switch
                          checked={u.is_active}
                          disabled={!canWrite || isSelf || statusMutation.isPending}
                          onCheckedChange={(checked) =>
                            statusMutation.mutate({ id: u.id, isActive: checked })
                          }
                          aria-label={`Cambiar estado de ${u.username}`}
                        />
                      </TableCell>
                      <TableCell>
                        <div className="font-medium text-slate-100">{u.full_name}</div>
                        <div className="font-mono text-xs text-cyan-300">@{u.username}</div>
                      </TableCell>
                      <TableCell className="text-xs text-slate-300">{u.email}</TableCell>
                      <TableCell>
                        <div className="flex flex-wrap gap-1">
                          {u.roles.map((r) => (
                            <Badge key={r.id} className="text-[11px]">
                              {r.display_name}
                            </Badge>
                          ))}
                        </div>
                      </TableCell>
                      <TableCell className="font-mono text-xs text-slate-400">
                        {formatDateTime(u.last_login_at, "Nunca")}
                      </TableCell>
                      {canWrite && (
                        <TableCell className="text-right">
                          <div className="inline-flex items-center gap-1">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setRolesUser(u);
                                setSelectedRoleIds(u.roles.map((r) => r.id));
                              }}
                            >
                              <Shield className="h-3.5 w-3.5 text-cyan-400" />
                              Roles
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              title="Editar usuario"
                              onClick={() => {
                                setEditingUser(u);
                                setEditFullName(u.full_name);
                                setEditEmail(u.email);
                              }}
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              title="Restablecer contraseña"
                              onClick={() => {
                                setPwdUser(u);
                                setNewPassword("");
                              }}
                            >
                              <KeyRound className="h-3.5 w-3.5 text-amber-400" />
                            </Button>
                          </div>
                        </TableCell>
                      )}
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
            <Pagination
              page={usersQuery.data?.page ?? page}
              pageSize={usersQuery.data?.page_size ?? pageSize}
              total={usersQuery.data?.total ?? 0}
              pages={usersQuery.data?.pages ?? 1}
              onPageChange={setPage}
              onPageSizeChange={(sz) => {
                setPageSize(sz);
                setPage(1);
              }}
            />
          </>
        )}
      </Card>

      {/* Create User Modal */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Crear cuenta de operador</DialogTitle>
            <DialogDescription>
              Asigne credenciales iniciales conformes a la política de contraseñas y seleccione sus
              roles.
            </DialogDescription>
          </DialogHeader>

          <form
            onSubmit={createForm.handleSubmit((vals) => createMutation.mutate(vals))}
            className="space-y-4"
          >
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="cu-user">Usuario</Label>
                <Input id="cu-user" {...createForm.register("username")} />
                {createForm.formState.errors.username && (
                  <p className="text-xs text-rose-400">
                    {createForm.formState.errors.username.message}
                  </p>
                )}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cu-name">Nombre completo</Label>
                <Input id="cu-name" {...createForm.register("full_name")} />
                {createForm.formState.errors.full_name && (
                  <p className="text-xs text-rose-400">
                    {createForm.formState.errors.full_name.message}
                  </p>
                )}
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="cu-email">Correo electrónico</Label>
              <Input id="cu-email" type="email" {...createForm.register("email")} />
              {createForm.formState.errors.email && (
                <p className="text-xs text-rose-400">{createForm.formState.errors.email.message}</p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="cu-pwd">Contraseña inicial</Label>
              <Input id="cu-pwd" type="password" {...createForm.register("password")} />
              {createForm.formState.errors.password && (
                <p className="text-xs text-rose-400">
                  {createForm.formState.errors.password.message}
                </p>
              )}
            </div>

            <div className="space-y-1.5">
              <Label>Roles asignados</Label>
              <div className="grid grid-cols-2 gap-2">
                {rolesQuery.data?.map((role) => {
                  const checked = createRoleIds.includes(role.id);
                  return (
                    <label
                      key={role.id}
                      className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setCreateRoleIds((prev) =>
                            checked ? prev.filter((x) => x !== role.id) : [...prev, role.id]
                          )
                        }
                      />
                      <span>{role.display_name}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
                Cancelar
              </Button>
              <Button type="submit" isLoading={createMutation.isPending}>
                Crear usuario
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Edit User Modal */}
      <Dialog open={editingUser !== null} onOpenChange={(open) => !open && setEditingUser(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Editar usuario @{editingUser?.username}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="eu-name">Nombre completo</Label>
              <Input
                id="eu-name"
                value={editFullName}
                onChange={(e) => setEditFullName(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="eu-email">Correo electrónico</Label>
              <Input
                id="eu-email"
                type="email"
                value={editEmail}
                onChange={(e) => setEditEmail(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditingUser(null)}>
              Cancelar
            </Button>
            <Button onClick={() => updateMutation.mutate()} isLoading={updateMutation.isPending}>
              Guardar cambios
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Role Assignment Modal */}
      <Dialog open={rolesUser !== null} onOpenChange={(open) => !open && setRolesUser(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Roles de @{rolesUser?.username}</DialogTitle>
            <DialogDescription>
              Seleccione los perfiles RBAC que determinan los permisos efectivos del usuario.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            {rolesQuery.data?.map((role) => {
              const checked = selectedRoleIds.includes(role.id);
              return (
                <label
                  key={role.id}
                  className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs"
                >
                  <input
                    type="checkbox"
                    className="mt-0.5"
                    checked={checked}
                    onChange={() =>
                      setSelectedRoleIds((prev) =>
                        checked ? prev.filter((x) => x !== role.id) : [...prev, role.id]
                      )
                    }
                  />
                  <div>
                    <p className="font-semibold text-slate-100">{role.display_name}</p>
                    <p className="text-slate-400">{role.description}</p>
                  </div>
                </label>
              );
            })}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRolesUser(null)}>
              Cancelar
            </Button>
            <Button onClick={() => rolesMutation.mutate()} isLoading={rolesMutation.isPending}>
              Actualizar roles
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Admin Password Reset Modal */}
      <Dialog open={pwdUser !== null} onOpenChange={(open) => !open && setPwdUser(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Restablecer contraseña de @{pwdUser?.username}</DialogTitle>
            <DialogDescription>
              Mínimo 10 caracteres incluyendo mayúscula, minúscula, número y símbolo.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-1.5">
            <Label htmlFor="adm-pwd">Nueva contraseña</Label>
            <Input
              id="adm-pwd"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setPwdUser(null)}>
              Cancelar
            </Button>
            <Button
              onClick={() => resetPwdMutation.mutate()}
              isLoading={resetPwdMutation.isPending}
            >
              Confirmar nueva contraseña
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
