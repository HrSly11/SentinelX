import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Laptop, ShieldCheck, Trash2, UserCheck } from "lucide-react";
import { toast } from "sonner";
import {
  changeMyPassword,
  listMySessions,
  revokeMySession,
  updateMe,
} from "@/api/auth";
import { useAuth } from "@/auth/AuthContext";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Input";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/Surface";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime, formatRelativeTime } from "@/lib/format";
import { getRoleLabel } from "@/lib/labels";
import { passwordPolicySchema } from "@/lib/validation";

const profileSchema = z.object({
  full_name: z.string().trim().min(2, "Ingrese su nombre completo."),
  email: z.string().trim().email("Ingrese un correo electrónico válido."),
});

const passwordSchema = z
  .object({
    current_password: z.string().min(1, "Ingrese su contraseña actual."),
    new_password: passwordPolicySchema,
    confirm_password: z.string().min(1, "Confirme la nueva contraseña."),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    message: "Las contraseñas no coinciden.",
    path: ["confirm_password"],
  });

type ProfileFormValues = z.infer<typeof profileSchema>;
type PasswordFormValues = z.infer<typeof passwordSchema>;

export function ProfilePage() {
  const { t } = useI18n();
  const { user, refreshMe } = useAuth();
  const queryClient = useQueryClient();
  const [sessionToRevoke, setSessionToRevoke] = useState<number | null>(null);

  const profileForm = useForm<ProfileFormValues>({
    resolver: zodResolver(profileSchema),
    values: {
      full_name: user?.full_name ?? "",
      email: user?.email ?? "",
    },
  });

  const passwordForm = useForm<PasswordFormValues>({
    resolver: zodResolver(passwordSchema),
    defaultValues: {
      current_password: "",
      new_password: "",
      confirm_password: "",
    },
  });

  const sessionsQuery = useQuery({
    queryKey: ["auth", "my-sessions"],
    queryFn: listMySessions,
  });

  const updateProfileMutation = useMutation({
    mutationFn: updateMe,
    onSuccess: async () => {
      await refreshMe();
      toast.success("Datos de perfil actualizados.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const changePasswordMutation = useMutation({
    mutationFn: changeMyPassword,
    onSuccess: () => {
      passwordForm.reset();
      toast.success("Contraseña actualizada exitosamente.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const revokeSessionMutation = useMutation({
    mutationFn: revokeMySession,
    onSuccess: () => {
      setSessionToRevoke(null);
      void queryClient.invalidateQueries({ queryKey: ["auth", "my-sessions"] });
      toast.success("Sesión revocada correctamente.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("profile.title")}
        description={t("profile.description")}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Profile details */}
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-cyan-400" />
              <CardTitle>Información del operador</CardTitle>
            </div>
            <CardDescription>
              Usuario: <span className="font-mono text-slate-300">@{user?.username}</span> · Último
              acceso: {formatDateTime(user?.last_login_at)}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-slate-400">Roles asignados:</span>
              {(user?.roles ?? []).map((r) => (
                <Badge key={r} className="border-cyan-800/60 bg-cyan-950/50 text-cyan-300">
                  {getRoleLabel(r)}
                </Badge>
              ))}
            </div>

            <form
              onSubmit={profileForm.handleSubmit((vals) => updateProfileMutation.mutate(vals))}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="full_name">Nombre completo</Label>
                <Input id="full_name" {...profileForm.register("full_name")} />
                {profileForm.formState.errors.full_name && (
                  <p className="text-xs text-rose-400">
                    {profileForm.formState.errors.full_name.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="email">Correo electrónico</Label>
                <Input id="email" type="email" {...profileForm.register("email")} />
                {profileForm.formState.errors.email && (
                  <p className="text-xs text-rose-400">
                    {profileForm.formState.errors.email.message}
                  </p>
                )}
              </div>

              <Button type="submit" isLoading={updateProfileMutation.isPending}>
                Guardar cambios
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Password change */}
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-cyan-400" />
              <CardTitle>Cambio de contraseña</CardTitle>
            </div>
            <CardDescription>
              Exige mínimo 10 caracteres con mayúscula, minúscula, dígito y carácter especial.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={passwordForm.handleSubmit((vals) =>
                changePasswordMutation.mutate({
                  current_password: vals.current_password,
                  new_password: vals.new_password,
                })
              )}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="current_password">Contraseña actual</Label>
                <Input
                  id="current_password"
                  type="password"
                  {...passwordForm.register("current_password")}
                />
                {passwordForm.formState.errors.current_password && (
                  <p className="text-xs text-rose-400">
                    {passwordForm.formState.errors.current_password.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="new_password">Nueva contraseña</Label>
                <Input
                  id="new_password"
                  type="password"
                  {...passwordForm.register("new_password")}
                />
                {passwordForm.formState.errors.new_password && (
                  <p className="text-xs text-rose-400">
                    {passwordForm.formState.errors.new_password.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="confirm_password">Confirmar nueva contraseña</Label>
                <Input
                  id="confirm_password"
                  type="password"
                  {...passwordForm.register("confirm_password")}
                />
                {passwordForm.formState.errors.confirm_password && (
                  <p className="text-xs text-rose-400">
                    {passwordForm.formState.errors.confirm_password.message}
                  </p>
                )}
              </div>

              <Button type="submit" variant="secondary" isLoading={changePasswordMutation.isPending}>
                Actualizar contraseña
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Active personal sessions */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Laptop className="h-4 w-4 text-cyan-400" />
            <CardTitle>Mis sesiones activas</CardTitle>
          </div>
          <CardDescription>
            Dispositivos y navegadores con refresh tokens vigentes asociados a su cuenta.
          </CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          {sessionsQuery.isLoading ? (
            <TableSkeleton rows={3} />
          ) : sessionsQuery.isError ? (
            <div className="p-4">
              <ErrorState error={sessionsQuery.error} onRetry={() => void sessionsQuery.refetch()} />
            </div>
          ) : (sessionsQuery.data ?? []).length === 0 ? (
            <EmptyState title="No se encontraron sesiones activas" />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Estado</TableHead>
                  <TableHead>Dirección IP</TableHead>
                  <TableHead>Agente de usuario</TableHead>
                  <TableHead>Inicio</TableHead>
                  <TableHead>Última actividad</TableHead>
                  <TableHead>Expira</TableHead>
                  <TableHead className="text-right">Acción</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {sessionsQuery.data?.map((sess) => (
                  <TableRow key={sess.id}>
                    <TableCell>
                      {sess.current ? (
                        <Badge className="border-emerald-800/70 bg-emerald-950/60 text-emerald-300">
                          <ShieldCheck className="h-3 w-3" />
                          Sesión actual
                        </Badge>
                      ) : (
                        <Badge>Activa</Badge>
                      )}
                    </TableCell>
                    <TableCell className="font-mono text-xs">{sess.ip_address ?? "—"}</TableCell>
                    <TableCell className="max-w-xs truncate text-xs text-slate-400">
                      {sess.user_agent ?? "—"}
                    </TableCell>
                    <TableCell className="text-xs">{formatDateTime(sess.created_at)}</TableCell>
                    <TableCell className="text-xs text-slate-400">
                      {formatRelativeTime(sess.last_seen_at)}
                    </TableCell>
                    <TableCell className="text-xs text-slate-400">
                      {formatDateTime(sess.expires_at)}
                    </TableCell>
                    <TableCell className="text-right">
                      {!sess.current && (
                        <Button
                          variant="dangerOutline"
                          size="sm"
                          onClick={() => setSessionToRevoke(sess.id)}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Revocar
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <ConfirmDialog
        open={sessionToRevoke !== null}
        onOpenChange={(open) => !open && setSessionToRevoke(null)}
        title="Revocar sesión activa"
        description="El dispositivo seleccionado perderá acceso inmediatamente cuando intente renovar su token."
        confirmLabel="Revocar sesión"
        isLoading={revokeSessionMutation.isPending}
        onConfirm={() => sessionToRevoke !== null && revokeSessionMutation.mutate(sessionToRevoke)}
      />
    </div>
  );
}
