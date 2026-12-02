import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check, CheckCheck, ExternalLink, Send } from "lucide-react";
import { toast } from "sonner";
import {
  listAllNotifications,
  listMyNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  testSlackNotification,
} from "@/api/platform";
import { usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { NotificationStatusBadge } from "@/components/common/StatusBadge";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import { Label } from "@/components/ui/Input";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime, formatRelativeTime } from "@/lib/format";
import {
  NOTIFICATION_CHANNEL_LABELS,
  NOTIFICATION_STATUS_LABELS,
} from "@/lib/labels";
import {
  NOTIFICATION_CHANNELS,
  NOTIFICATION_STATUSES,
  type NotificationChannel,
  type NotificationStatus,
} from "@/types/api";

function resolveRelatedLink(relatedType: string | null, relatedId: number | null): string | null {
  if (!relatedType || !relatedId) return null;
  if (relatedType === "alert") return `/alerts/${relatedId}`;
  if (relatedType === "correlation") return `/correlations/${relatedId}`;
  if (relatedType === "incident") return `/incidents/${relatedId}`;
  if (relatedType === "event") return `/events/${relatedId}`;
  return null;
}

export function NotificationsPage() {
  const { t } = useI18n();
  const canReadAll = usePermission("notifications:read");
  const canWrite = usePermission("notifications:write");
  const queryClient = useQueryClient();

  const [myPage, setMyPage] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);

  const [allPage, setAllPage] = useState(1);
  const [channel, setChannel] = useState<NotificationChannel | "">("");
  const [status, setStatus] = useState<NotificationStatus | "">("");

  const myQuery = useQuery({
    queryKey: ["notifications", "me", { myPage, unreadOnly }],
    queryFn: () =>
      listMyNotifications({
        page: myPage,
        page_size: 20,
        unread_only: unreadOnly ? true : undefined,
      }),
  });

  const allQuery = useQuery({
    queryKey: ["notifications", "all", { allPage, channel, status }],
    queryFn: () =>
      listAllNotifications({
        page: allPage,
        page_size: 20,
        channel: channel || undefined,
        status: status || undefined,
      }),
    enabled: canReadAll,
  });

  const markReadMutation = useMutation({
    mutationFn: markNotificationRead,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const markAllMutation = useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
      toast.success("Todas las notificaciones marcadas como leídas.");
    },
  });

  const testSlackMutation = useMutation({
    mutationFn: testSlackNotification,
    onSuccess: (res) => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
      if (res.status === "sent") {
        toast.success(`Mensaje entregado en Slack: ${res.detail}`);
      } else {
        toast.info(`Estado "${res.status}": ${res.detail}`);
      }
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("notifications.title")}
        description={t("notifications.description")}
        actions={
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={() => markAllMutation.mutate()}
              isLoading={markAllMutation.isPending}
            >
              <CheckCheck className="h-4 w-4" />
              Marcar todas como leídas
            </Button>
            {canWrite && (
              <Button
                size="sm"
                onClick={() => testSlackMutation.mutate()}
                isLoading={testSlackMutation.isPending}
              >
                <Send className="h-3.5 w-3.5" />
                Probar Slack
              </Button>
            )}
          </>
        }
      />

      <Tabs defaultValue="me">
        <TabsList>
          <TabsTrigger value="me">Mis notificaciones (in-app)</TabsTrigger>
          {canReadAll && (
            <TabsTrigger value="all">Registro global de entregas (Slack / In-App)</TabsTrigger>
          )}
        </TabsList>

        <TabsContent value="me" className="space-y-4">
          <Card className="flex items-center justify-between p-4">
            <span className="text-xs text-slate-300">
              Visualizando avisos dirigidos a su cuenta y difusiones operativas del SOC.
            </span>
            <div className="flex items-center gap-2">
              <Label htmlFor="notif-unread">Solo no leídas</Label>
              <Switch
                id="notif-unread"
                checked={unreadOnly}
                onCheckedChange={(c) => {
                  setUnreadOnly(c);
                  setMyPage(1);
                }}
              />
            </div>
          </Card>

          <Card>
            {myQuery.isLoading ? (
              <TableSkeleton rows={5} />
            ) : myQuery.isError ? (
              <div className="p-4">
                <ErrorState error={myQuery.error} onRetry={() => void myQuery.refetch()} />
              </div>
            ) : (myQuery.data?.items ?? []).length === 0 ? (
              <EmptyState
                icon={<Bell className="h-5 w-5" />}
                title="No hay notificaciones en esta vista"
              />
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Estado</TableHead>
                      <TableHead>Severidad</TableHead>
                      <TableHead>Título / Mensaje</TableHead>
                      <TableHead>Referencia</TableHead>
                      <TableHead>Fecha</TableHead>
                      <TableHead className="text-right">Acción</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {myQuery.data?.items.map((n) => {
                      const targetUrl = resolveRelatedLink(n.related_type, n.related_id);
                      return (
                        <TableRow key={n.id}>
                          <TableCell>
                            {n.is_read ? (
                              <Badge className="text-slate-400">Leída</Badge>
                            ) : (
                              <Badge className="border-cyan-700 bg-cyan-950/70 text-cyan-300">
                                Nueva
                              </Badge>
                            )}
                          </TableCell>
                          <TableCell>
                            <SeverityBadge severity={n.severity} />
                          </TableCell>
                          <TableCell className="max-w-md">
                            <div className="font-medium text-slate-100">{n.title}</div>
                            <div className="text-xs text-slate-400">{n.message}</div>
                          </TableCell>
                          <TableCell>
                            {targetUrl ? (
                              <Link
                                to={targetUrl}
                                className="inline-flex items-center gap-1 font-mono text-xs text-cyan-400 hover:underline"
                              >
                                {n.related_type} #{n.related_id}
                                <ExternalLink className="h-3 w-3" />
                              </Link>
                            ) : (
                              <span className="text-xs text-slate-500">—</span>
                            )}
                          </TableCell>
                          <TableCell className="text-xs text-slate-400">
                            <div>{formatDateTime(n.created_at)}</div>
                            <div className="text-[11px]">{formatRelativeTime(n.created_at)}</div>
                          </TableCell>
                          <TableCell className="text-right">
                            {!n.is_read && (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => markReadMutation.mutate(n.id)}
                              >
                                <Check className="h-3.5 w-3.5 text-cyan-400" />
                                Marcar leída
                              </Button>
                            )}
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
                <Pagination
                  page={myQuery.data?.page ?? myPage}
                  pageSize={myQuery.data?.page_size ?? 20}
                  total={myQuery.data?.total ?? 0}
                  pages={myQuery.data?.pages ?? 1}
                  onPageChange={setMyPage}
                />
              </>
            )}
          </Card>
        </TabsContent>

        {canReadAll && (
          <TabsContent value="all" className="space-y-4">
            <Card className="p-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:max-w-lg">
                <Select
                  aria-label="Filtrar por canal"
                  value={channel}
                  onChange={(e) => {
                    setChannel(e.target.value as NotificationChannel | "");
                    setAllPage(1);
                  }}
                >
                  <option value="">Todos los canales</option>
                  {NOTIFICATION_CHANNELS.map((ch) => (
                    <option key={ch} value={ch}>
                      {NOTIFICATION_CHANNEL_LABELS[ch]}
                    </option>
                  ))}
                </Select>

                <Select
                  aria-label="Filtrar por estado de envío"
                  value={status}
                  onChange={(e) => {
                    setStatus(e.target.value as NotificationStatus | "");
                    setAllPage(1);
                  }}
                >
                  <option value="">Todos los estados de envío</option>
                  {NOTIFICATION_STATUSES.map((st) => (
                    <option key={st} value={st}>
                      {NOTIFICATION_STATUS_LABELS[st]}
                    </option>
                  ))}
                </Select>
              </div>
            </Card>

            <Card>
              {allQuery.isLoading ? (
                <TableSkeleton rows={6} />
              ) : allQuery.isError ? (
                <div className="p-4">
                  <ErrorState error={allQuery.error} onRetry={() => void allQuery.refetch()} />
                </div>
              ) : (allQuery.data?.items ?? []).length === 0 ? (
                <EmptyState title="No se registran envíos con estos criterios" />
              ) : (
                <>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>ID / Canal</TableHead>
                        <TableHead>Estado</TableHead>
                        <TableHead>Severidad</TableHead>
                        <TableHead>Contenido</TableHead>
                        <TableHead>Despachada</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {allQuery.data?.items.map((n) => (
                        <TableRow key={n.id}>
                          <TableCell>
                            <div className="font-mono text-xs text-slate-200">#{n.id}</div>
                            <Badge className="mt-0.5 text-[10px]">
                              {NOTIFICATION_CHANNEL_LABELS[n.channel]}
                            </Badge>
                          </TableCell>
                          <TableCell>
                            <NotificationStatusBadge status={n.status} />
                            {n.error && (
                              <p className="mt-1 max-w-xs truncate text-[11px] text-rose-400">
                                {n.error}
                              </p>
                            )}
                          </TableCell>
                          <TableCell>
                            <SeverityBadge severity={n.severity} />
                          </TableCell>
                          <TableCell className="max-w-md">
                            <div className="font-medium text-slate-100">{n.title}</div>
                            <div className="text-xs text-slate-400">{n.message}</div>
                          </TableCell>
                          <TableCell className="font-mono text-xs text-slate-400">
                            {formatDateTime(n.sent_at ?? n.created_at)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                  <Pagination
                    page={allQuery.data?.page ?? allPage}
                    pageSize={allQuery.data?.page_size ?? 20}
                    total={allQuery.data?.total ?? 0}
                    pages={allQuery.data?.pages ?? 1}
                    onPageChange={setAllPage}
                  />
                </>
              )}
            </Card>
          </TabsContent>
        )}
      </Tabs>
    </div>
  );
}
