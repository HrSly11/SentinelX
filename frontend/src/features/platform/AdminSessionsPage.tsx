import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, RefreshCw, ShieldCheck, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { listAdminSessions, revokeAdminSession } from "@/api/platform";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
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
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime, formatRelativeTime } from "@/lib/format";
import type { AdminSession } from "@/types/api";

export function AdminSessionsPage() {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const [sessionToRevoke, setSessionToRevoke] = useState<AdminSession | null>(null);

  const sessionsQuery = useQuery({
    queryKey: ["admin", "sessions"],
    queryFn: listAdminSessions,
  });

  const revokeMutation = useMutation({
    mutationFn: (id: number) => revokeAdminSession(id),
    onSuccess: () => {
      setSessionToRevoke(null);
      void queryClient.invalidateQueries({ queryKey: ["admin", "sessions"] });
      toast.success("Sesión revocada exitosamente.");
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("sessions.title")}
        description={t("sessions.description")}
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void sessionsQuery.refetch()}
            isLoading={sessionsQuery.isFetching}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Actualizar
          </Button>
        }
      />

      <Card>
        {sessionsQuery.isLoading ? (
          <TableSkeleton rows={5} />
        ) : sessionsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={sessionsQuery.error} onRetry={() => void sessionsQuery.refetch()} />
          </div>
        ) : (sessionsQuery.data ?? []).length === 0 ? (
          <EmptyState
            icon={<BookOpen className="h-5 w-5" />}
            title="No hay sesiones activas registradas"
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>ID</TableHead>
                <TableHead>Operador</TableHead>
                <TableHead>Dirección IP</TableHead>
                <TableHead>Agente de usuario</TableHead>
                <TableHead>Inicio de sesión</TableHead>
                <TableHead>Última actividad</TableHead>
                <TableHead>Expiración</TableHead>
                <TableHead className="text-right">Acción</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sessionsQuery.data?.map((sess) => {
                const username = sess.username ?? sess.user?.username ?? `ID ${sess.user_id ?? "?"}`;
                const fullName = sess.full_name ?? sess.user?.full_name;
                return (
                  <TableRow key={sess.id}>
                    <TableCell className="font-mono text-xs">#{sess.id}</TableCell>
                    <TableCell>
                      <div className="flex items-center gap-2">
                        <div>
                          {fullName && (
                            <div className="text-xs font-medium text-slate-100">{fullName}</div>
                          )}
                          <div className="font-mono text-xs text-cyan-300">@{username}</div>
                        </div>
                        {sess.current && (
                          <Badge className="border-emerald-800/70 bg-emerald-950/60 text-[10px] text-emerald-300">
                            <ShieldCheck className="h-3 w-3" />
                            Actual
                          </Badge>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="font-mono text-xs">{sess.ip_address || "—"}</TableCell>
                    <TableCell className="max-w-xs truncate text-xs text-slate-400">
                      {sess.user_agent || "—"}
                    </TableCell>
                    <TableCell className="font-mono text-xs">
                      {formatDateTime(sess.created_at)}
                    </TableCell>
                    <TableCell className="text-xs text-slate-400">
                      {formatRelativeTime(sess.last_seen_at)}
                    </TableCell>
                    <TableCell className="font-mono text-xs text-slate-400">
                      {formatDateTime(sess.expires_at)}
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        variant="dangerOutline"
                        size="sm"
                        disabled={sess.current}
                        onClick={() => setSessionToRevoke(sess)}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Revocar
                      </Button>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </Card>

      <ConfirmDialog
        open={sessionToRevoke !== null}
        onOpenChange={(open) => !open && setSessionToRevoke(null)}
        title="Forzar cierre de sesión"
        description="El operador afectado deberá volver a autenticarse cuando expire su token de acceso."
        confirmLabel="Revocar sesión"
        isLoading={revokeMutation.isPending}
        onConfirm={() => sessionToRevoke && revokeMutation.mutate(sessionToRevoke.id)}
      />
    </div>
  );
}
