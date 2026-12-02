import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  CheckCircle2,
  Download,
  Eye,
  RotateCcw,
  ScrollText,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { toast } from "sonner";
import {
  exportAuditLogsCsv,
  getAuditFilters,
  listAuditLogs,
  listModuleSessions,
  verifyAuditChain,
} from "@/api/audit";
import { listUserOptions } from "@/api/users";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { AuditResultBadge } from "@/components/common/StatusBadge";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { useI18n } from "@/i18n/I18nContext";
import { getBlobErrorMessage, getErrorMessage } from "@/lib/errors";
import {
  formatDateTime,
  formatDurationSeconds,
  formatNumber,
  toIsoFromLocalInput,
} from "@/lib/format";
import { getAuditResultLabel, getModuleLabel } from "@/lib/labels";
import {
  AUDIT_RESULTS,
  type AuditLog,
  type AuditResult,
  type AuditVerifyResult,
} from "@/types/api";

export function AuditPage() {
  const { language, t } = useI18n();

  // Tab 1 filters
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [userId, setUserId] = useState<string>("");
  const [username, setUsername] = useState("");
  const [module, setModule] = useState("");
  const [action, setAction] = useState("");
  const [result, setResult] = useState<AuditResult | "">("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  // Tab 2 filters
  const [sessPage, setSessPage] = useState(1);
  const [sessUserId, setSessUserId] = useState<string>("");
  const [sessModule, setSessModule] = useState("");
  const [sessDateFrom, setSessDateFrom] = useState("");
  const [sessDateTo, setSessDateTo] = useState("");

  const [selectedLog, setSelectedLog] = useState<AuditLog | null>(null);
  const [verifyBanner, setVerifyBanner] = useState<AuditVerifyResult | null>(null);

  const usersOptionsQuery = useQuery({
    queryKey: ["users", "options"],
    queryFn: listUserOptions,
  });

  const filtersQuery = useQuery({
    queryKey: ["audit", "filters"],
    queryFn: getAuditFilters,
  });

  const availableModules = useMemo(() => {
    const set = new Set<string>(filtersQuery.data?.modules ?? []);
    set.add("ui");
    set.add("chatbot");
    return Array.from(set).sort();
  }, [filtersQuery.data?.modules]);

  const logsQuery = useQuery({
    queryKey: [
      "audit",
      "logs",
      { page, pageSize, userId, username, module, action, result, dateFrom, dateTo },
    ],
    queryFn: () =>
      listAuditLogs({
        page,
        page_size: pageSize,
        user_id: userId ? Number(userId) : undefined,
        username: username || undefined,
        module: module || undefined,
        action: action || undefined,
        result: result || undefined,
        date_from: toIsoFromLocalInput(dateFrom),
        date_to: toIsoFromLocalInput(dateTo),
      }),
  });

  const sessionsQuery = useQuery({
    queryKey: [
      "audit",
      "module-sessions",
      { sessPage, sessUserId, sessModule, sessDateFrom, sessDateTo },
    ],
    queryFn: () =>
      listModuleSessions({
        page: sessPage,
        page_size: 20,
        user_id: sessUserId ? Number(sessUserId) : undefined,
        module: sessModule || undefined,
        date_from: toIsoFromLocalInput(sessDateFrom),
        date_to: toIsoFromLocalInput(sessDateTo),
      }),
  });

  const verifyMutation = useMutation({
    mutationFn: verifyAuditChain,
    onSuccess: (res) => {
      setVerifyBanner(res);
      if (res.valid) {
        toast.success(t("audit.chainValidToast", { count: res.checked }));
      } else {
        toast.error(
          t("audit.chainInvalidToast", { id: res.first_invalid_id ?? "?" })
        );
      }
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const exportCsvMutation = useMutation({
    mutationFn: () =>
      exportAuditLogsCsv({
        module: module || undefined,
        action: action || undefined,
        username: username || undefined,
        result: result || undefined,
        limit: 5000,
      }),
    onSuccess: ({ filename }) => {
      toast.success(t("audit.exportSuccess", { filename }));
    },
    onError: async (err) => {
      const msg = await getBlobErrorMessage(err);
      toast.error(msg);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("audit.title")}
        description={t("audit.description")}
        actions={
          <>
            <Button
              variant="outline"
              onClick={() => exportCsvMutation.mutate()}
              isLoading={exportCsvMutation.isPending}
            >
              <Download className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
              {t("audit.exportCsv")}
            </Button>
            <Button
              variant="secondary"
              onClick={() => verifyMutation.mutate()}
              isLoading={verifyMutation.isPending}
            >
              <ShieldCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              {t("audit.verifyChain")}
            </Button>
          </>
        }
      />

      {verifyBanner && (
        <div
          role="status"
          className={`flex items-center justify-between gap-4 rounded-xl border px-4 py-3 text-xs ${
            verifyBanner.valid
              ? "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-200"
              : "border-rose-300 bg-rose-50 text-rose-900 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-200"
          }`}
        >
          <div className="flex items-center gap-2.5">
            {verifyBanner.valid ? (
              <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
            ) : (
              <ShieldAlert className="h-5 w-5 text-rose-600 dark:text-rose-400" />
            )}
            <div>
              <p className="font-semibold">
                {verifyBanner.valid
                  ? t("audit.chainValidTitle")
                  : t("audit.chainInvalidTitle", { id: verifyBanner.first_invalid_id ?? "?" })}
              </p>
              <p className="opacity-85">
                {t("audit.auditedCount", { count: formatNumber(verifyBanner.checked) })}
              </p>
            </div>
          </div>
          <Button variant="ghost" size="sm" onClick={() => setVerifyBanner(null)}>
            {t("common.close")}
          </Button>
        </div>
      )}

      <Tabs defaultValue="logs">
        <TabsList>
          <TabsTrigger value="logs">{t("audit.tab.logs")}</TabsTrigger>
          <TabsTrigger value="sessions">{t("audit.tab.sessions")}</TabsTrigger>
        </TabsList>

        <TabsContent value="logs" className="space-y-4">
          <Card className="p-4 space-y-3">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1">
                <Label>{t("audit.filter.user")}</Label>
                <Input
                  placeholder={t("audit.filter.userPlaceholder")}
                  value={username}
                  onChange={(e) => {
                    setUsername(e.target.value);
                    setPage(1);
                  }}
                />
              </div>

              <div className="space-y-1">
                <Label>{t("audit.filter.module")}</Label>
                <Select
                  value={module}
                  onChange={(e) => {
                    setModule(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">{t("audit.filter.allModules")}</option>
                  {availableModules.map((m) => (
                    <option key={m} value={m}>
                      {getModuleLabel(m, language)}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1">
                <Label>{t("audit.filter.action")}</Label>
                <Select
                  value={action}
                  onChange={(e) => {
                    setAction(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">{t("audit.filter.allActions")}</option>
                  {filtersQuery.data?.actions.map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1">
                <Label>{t("audit.filter.result")}</Label>
                <Select
                  value={result}
                  onChange={(e) => {
                    setResult(e.target.value as AuditResult | "");
                    setPage(1);
                  }}
                >
                  <option value="">{t("audit.filter.anyResult")}</option>
                  {AUDIT_RESULTS.map((r) => (
                    <option key={r} value={r}>
                      {getAuditResultLabel(r, language)}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="grid gap-3 border-t border-slate-200 pt-3 dark:border-slate-800/70 sm:grid-cols-4">
              <div className="space-y-1">
                <Label>{t("audit.filter.account")}</Label>
                <Select
                  value={userId}
                  onChange={(e) => {
                    setUserId(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">{t("audit.filter.anyUser")}</option>
                  {usersOptionsQuery.data?.map((u) => (
                    <option key={u.id} value={String(u.id)}>
                      {u.full_name} ({u.username})
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1">
                <Label>{t("common.from")}</Label>
                <Input
                  type="datetime-local"
                  value={dateFrom}
                  onChange={(e) => {
                    setDateFrom(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
              <div className="space-y-1">
                <Label>{t("common.to")}</Label>
                <Input
                  type="datetime-local"
                  value={dateTo}
                  onChange={(e) => {
                    setDateTo(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
              <div className="flex items-end">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setUserId("");
                    setUsername("");
                    setModule("");
                    setAction("");
                    setResult("");
                    setDateFrom("");
                    setDateTo("");
                    setPage(1);
                  }}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  {t("common.clearFilters")}
                </Button>
              </div>
            </div>
          </Card>

          <Card>
            {logsQuery.isLoading ? (
              <TableSkeleton rows={8} />
            ) : logsQuery.isError ? (
              <div className="p-4">
                <ErrorState error={logsQuery.error} onRetry={() => void logsQuery.refetch()} />
              </div>
            ) : (logsQuery.data?.items ?? []).length === 0 ? (
              <EmptyState icon={<ScrollText className="h-5 w-5" />} title={t("audit.emptyLogs")} />
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>{t("audit.col.idDate")}</TableHead>
                      <TableHead>{t("audit.col.actorIp")}</TableHead>
                      <TableHead>{t("audit.col.moduleAction")}</TableHead>
                      <TableHead>{t("audit.col.entity")}</TableHead>
                      <TableHead>{t("audit.col.result")}</TableHead>
                      <TableHead>{t("audit.col.hash")}</TableHead>
                      <TableHead className="text-right">{t("audit.col.details")}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {logsQuery.data?.items.map((log) => (
                      <TableRow key={log.id}>
                        <TableCell>
                          <div className="font-mono text-xs text-slate-900 dark:text-slate-200">
                            #{log.id}
                          </div>
                          <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                            {formatDateTime(log.created_at)}
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="font-mono text-xs font-medium text-cyan-700 dark:text-cyan-300">
                            {log.username || t("common.anonymous")}
                          </div>
                          <div className="font-mono text-[11px] text-slate-500">
                            {log.ip_address || "—"}
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="flex items-center gap-1.5 text-xs text-slate-800 dark:text-slate-200">
                            <span>{getModuleLabel(log.module, language)}</span>
                            {(log.module === "ui" || log.module === "chatbot") && (
                              <Badge className="border-indigo-200 bg-indigo-50 text-[10px] text-indigo-700 dark:border-indigo-800/70 dark:bg-indigo-950/60 dark:text-indigo-300">
                                {log.module}
                              </Badge>
                            )}
                          </div>
                          <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                            {log.action}
                          </div>
                        </TableCell>
                        <TableCell className="font-mono text-xs text-slate-700 dark:text-slate-300">
                          {log.entity_type
                            ? `${log.entity_type}${log.entity_id ? `:${log.entity_id}` : ""}`
                            : "—"}
                        </TableCell>
                        <TableCell>
                          <AuditResultBadge result={log.result} />
                        </TableCell>
                        <TableCell>
                          <Badge
                            title={log.hash}
                            className="font-mono text-[10px] text-slate-700 dark:text-slate-300"
                          >
                            {log.hash.slice(0, 12)}…
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setSelectedLog(log)}
                          >
                            <Eye className="h-3.5 w-3.5" />
                            JSON
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <Pagination
                  page={logsQuery.data?.page ?? page}
                  pageSize={logsQuery.data?.page_size ?? pageSize}
                  total={logsQuery.data?.total ?? 0}
                  pages={logsQuery.data?.pages ?? 1}
                  onPageChange={setPage}
                  onPageSizeChange={(sz) => {
                    setPageSize(sz);
                    setPage(1);
                  }}
                />
              </>
            )}
          </Card>
        </TabsContent>

        <TabsContent value="sessions" className="space-y-4">
          <Card className="p-4">
            <div className="grid gap-3 sm:grid-cols-5">
              <div className="space-y-1">
                <Label>{t("audit.filter.user")}</Label>
                <Select
                  value={sessUserId}
                  onChange={(e) => {
                    setSessUserId(e.target.value);
                    setSessPage(1);
                  }}
                >
                  <option value="">{t("audit.filter.allUsers")}</option>
                  {usersOptionsQuery.data?.map((u) => (
                    <option key={u.id} value={String(u.id)}>
                      {u.full_name} ({u.username})
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1">
                <Label>{t("audit.filter.visitedModule")}</Label>
                <Select
                  value={sessModule}
                  onChange={(e) => {
                    setSessModule(e.target.value);
                    setSessPage(1);
                  }}
                >
                  <option value="">{t("audit.filter.allModules")}</option>
                  {availableModules.map((m) => (
                    <option key={m} value={m}>
                      {getModuleLabel(m, language)}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1">
                <Label>{t("audit.filter.enteredFrom")}</Label>
                <Input
                  type="datetime-local"
                  value={sessDateFrom}
                  onChange={(e) => {
                    setSessDateFrom(e.target.value);
                    setSessPage(1);
                  }}
                />
              </div>
              <div className="space-y-1">
                <Label>{t("audit.filter.enteredTo")}</Label>
                <Input
                  type="datetime-local"
                  value={sessDateTo}
                  onChange={(e) => {
                    setSessDateTo(e.target.value);
                    setSessPage(1);
                  }}
                />
              </div>
              <div className="flex items-end">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setSessUserId("");
                    setSessModule("");
                    setSessDateFrom("");
                    setSessDateTo("");
                    setSessPage(1);
                  }}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  {t("common.clearFilters")}
                </Button>
              </div>
            </div>
          </Card>

          <Card>
            {sessionsQuery.isLoading ? (
              <TableSkeleton rows={6} />
            ) : sessionsQuery.isError ? (
              <div className="p-4">
                <ErrorState
                  error={sessionsQuery.error}
                  onRetry={() => void sessionsQuery.refetch()}
                />
              </div>
            ) : (sessionsQuery.data?.items ?? []).length === 0 ? (
              <EmptyState title={t("audit.emptySessions")} />
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>ID</TableHead>
                      <TableHead>{t("audit.filter.user")}</TableHead>
                      <TableHead>{t("audit.filter.module")}</TableHead>
                      <TableHead>{t("audit.col.entry")}</TableHead>
                      <TableHead>{t("audit.col.exit")}</TableHead>
                      <TableHead>{t("audit.col.duration")}</TableHead>
                      <TableHead>{t("audit.col.ipAddress")}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {sessionsQuery.data?.items.map((ms) => (
                      <TableRow key={ms.id}>
                        <TableCell className="font-mono text-xs">#{ms.id}</TableCell>
                        <TableCell className="font-mono text-xs text-cyan-700 dark:text-cyan-300">
                          @{ms.username}
                        </TableCell>
                        <TableCell className="text-xs">
                          {getModuleLabel(ms.module, language)}
                        </TableCell>
                        <TableCell className="font-mono text-xs">
                          {formatDateTime(ms.entered_at)}
                        </TableCell>
                        <TableCell className="font-mono text-xs text-slate-500 dark:text-slate-400">
                          {formatDateTime(ms.exited_at, t("common.inModule"))}
                        </TableCell>
                        <TableCell className="font-mono text-xs text-slate-800 dark:text-slate-200">
                          {formatDurationSeconds(ms.duration_seconds)}
                        </TableCell>
                        <TableCell className="font-mono text-xs text-slate-500 dark:text-slate-400">
                          {ms.ip_address || "—"}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <Pagination
                  page={sessionsQuery.data?.page ?? sessPage}
                  pageSize={sessionsQuery.data?.page_size ?? 20}
                  total={sessionsQuery.data?.total ?? 0}
                  pages={sessionsQuery.data?.pages ?? 1}
                  onPageChange={setSessPage}
                />
              </>
            )}
          </Card>
        </TabsContent>
      </Tabs>

      {/* Audit Log JSON Inspector */}
      <Dialog open={selectedLog !== null} onOpenChange={(open) => !open && setSelectedLog(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle className="font-mono">
              {t("audit.dialog.title", { id: selectedLog?.id ?? "" })}
            </DialogTitle>
            <DialogDescription>{t("audit.dialog.desc")}</DialogDescription>
          </DialogHeader>
          {selectedLog && (
            <div className="space-y-3 text-xs">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-1 dark:border-slate-800 dark:bg-slate-950">
                <p>
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("audit.dialog.userAgent")}
                  </span>{" "}
                  <span className="font-mono text-slate-800 dark:text-slate-300">
                    {selectedLog.user_agent || "—"}
                  </span>
                </p>
                <p className="break-all">
                  <span className="text-slate-500 dark:text-slate-400">{t("audit.col.hash")}:</span>{" "}
                  <span className="font-mono text-cyan-700 dark:text-cyan-300">
                    {selectedLog.hash}
                  </span>
                </p>
              </div>
              <pre className="max-h-72 overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
                {JSON.stringify(selectedLog.details ?? {}, null, 2)}
              </pre>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
