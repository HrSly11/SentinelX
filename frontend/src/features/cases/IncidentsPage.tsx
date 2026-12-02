import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Plus, RotateCcw, Search, ShieldAlert } from "lucide-react";
import { toast } from "sonner";
import { createIncident, listAlerts, listIncidents } from "@/api/cases";
import { listUserOptions } from "@/api/users";
import { usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { CaseStatusBadge } from "@/components/common/StatusBadge";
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
import { formatRelativeTime, formatShortDateTime, toIsoFromLocalInput } from "@/lib/format";
import { getCaseStatusLabel, getSeverityLabel } from "@/lib/labels";
import { CASE_STATUSES, SEVERITIES, type CaseStatus, type Severity } from "@/types/api";

export function IncidentsPage() {
  const { language, t } = useI18n();
  const canWrite = usePermission("incidents:write");
  const canReadAlerts = usePermission("alerts:read");
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<CaseStatus | "">("");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [assignedToId, setAssignedToId] = useState<string>("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newSev, setNewSev] = useState<Severity>("high");
  const [newAssignee, setNewAssignee] = useState("");
  const [selectedAlertIds, setSelectedAlertIds] = useState<number[]>([]);

  const userOptionsQuery = useQuery({
    queryKey: ["users", "options"],
    queryFn: listUserOptions,
  });

  const openAlertsQuery = useQuery({
    queryKey: ["alerts", "for-incident"],
    queryFn: () => listAlerts({ page: 1, page_size: 30 }),
    enabled: createOpen && canReadAlerts,
  });

  const incidentsQuery = useQuery({
    queryKey: [
      "incidents",
      { page, pageSize, search, status, severity, assignedToId, dateFrom, dateTo },
    ],
    queryFn: () =>
      listIncidents({
        page,
        page_size: pageSize,
        search: search || undefined,
        status: status || undefined,
        severity: severity || undefined,
        assigned_to_id: assignedToId ? Number(assignedToId) : undefined,
        date_from: toIsoFromLocalInput(dateFrom),
        date_to: toIsoFromLocalInput(dateTo),
      }),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      if (!newTitle.trim() || !newDesc.trim()) {
        throw new Error("Complete el título y la descripción del incidente.");
      }
      return createIncident({
        title: newTitle.trim(),
        description: newDesc.trim(),
        severity: newSev,
        assigned_to_id: newAssignee ? Number(newAssignee) : null,
        alert_ids: selectedAlertIds.length > 0 ? selectedAlertIds : undefined,
      });
    },
    onSuccess: (inc) => {
      setCreateOpen(false);
      setNewTitle("");
      setNewDesc("");
      setSelectedAlertIds([]);
      void queryClient.invalidateQueries({ queryKey: ["incidents"] });
      toast.success(`Incidente ${inc.code} registrado.`);
      navigate(`/incidents/${inc.id}`);
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const toggleAlertLink = (id: number) => {
    setSelectedAlertIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("incidents.title")}
        description={t("incidents.description")}
        actions={
          canWrite ? (
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" />
              {t("incidents.create")}
            </Button>
          ) : undefined
        }
      />

      <Card className="p-4 space-y-3">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
            <Input
              placeholder={t("incidents.searchPlaceholder")}
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <Select
            aria-label={t("incidents.col.status")}
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as CaseStatus | "");
              setPage(1);
            }}
          >
            <option value="">{t("common.allStatuses")}</option>
            {CASE_STATUSES.map((cs) => (
              <option key={cs} value={cs}>
                {getCaseStatusLabel(cs, language)}
              </option>
            ))}
          </Select>

          <Select
            aria-label={t("incidents.col.severity")}
            value={severity}
            onChange={(e) => {
              setSeverity(e.target.value as Severity | "");
              setPage(1);
            }}
          >
            <option value="">{t("common.allSeverities")}</option>
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {getSeverityLabel(s, language)}
              </option>
            ))}
          </Select>

          <Select
            aria-label={t("incidents.col.assignee")}
            value={assignedToId}
            onChange={(e) => {
              setAssignedToId(e.target.value);
              setPage(1);
            }}
          >
            <option value="">{t("common.anyAssignee")}</option>
            {userOptionsQuery.data?.map((u) => (
              <option key={u.id} value={String(u.id)}>
                {u.full_name}
              </option>
            ))}
          </Select>
        </div>

        <div className="grid gap-3 border-t border-slate-200 pt-3 dark:border-slate-800/70 sm:grid-cols-3">
          <div className="space-y-1">
            <Label>{t("incidents.openedFrom")}</Label>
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
            <Label>{t("incidents.openedTo")}</Label>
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
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => {
                setSearch("");
                setStatus("");
                setSeverity("");
                setAssignedToId("");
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
        {incidentsQuery.isLoading ? (
          <TableSkeleton rows={6} />
        ) : incidentsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={incidentsQuery.error} onRetry={() => void incidentsQuery.refetch()} />
          </div>
        ) : (incidentsQuery.data?.items ?? []).length === 0 ? (
          <EmptyState
            icon={<ShieldAlert className="h-5 w-5" />}
            title={t("incidents.emptyTitle")}
            description={t("incidents.emptyDesc")}
          />
        ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("incidents.col.code")}</TableHead>
                  <TableHead>{t("incidents.col.title")}</TableHead>
                  <TableHead>{t("incidents.col.severity")}</TableHead>
                  <TableHead>{t("incidents.col.status")}</TableHead>
                  <TableHead>{t("incidents.col.assignee")}</TableHead>
                  <TableHead>{t("incidents.col.alerts")}</TableHead>
                  <TableHead>{t("incidents.col.opened")}</TableHead>
                  <TableHead className="text-right">{t("incidents.col.case")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {incidentsQuery.data?.items.map((inc) => (
                  <TableRow
                    key={inc.id}
                    className="cursor-pointer"
                    onClick={() => navigate(`/incidents/${inc.id}`)}
                  >
                    <TableCell className="font-mono text-xs font-bold text-cyan-700 dark:text-cyan-300">
                      {inc.code}
                    </TableCell>
                    <TableCell className="max-w-sm">
                      <div className="truncate font-medium text-slate-900 dark:text-slate-100">
                        {inc.title}
                      </div>
                      <div className="truncate text-xs text-slate-500 dark:text-slate-400">
                        {inc.description}
                      </div>
                    </TableCell>
                    <TableCell>
                      <SeverityBadge severity={inc.severity} />
                    </TableCell>
                    <TableCell>
                      <CaseStatusBadge status={inc.status} />
                    </TableCell>
                    <TableCell className="text-xs text-slate-700 dark:text-slate-300">
                      {inc.assigned_to ? inc.assigned_to.full_name : t("common.unassigned")}
                    </TableCell>
                    <TableCell>
                      <Badge className="font-mono text-xs">{inc.alert_count}</Badge>
                    </TableCell>
                    <TableCell className="text-xs text-slate-500 dark:text-slate-400">
                      <div>{formatShortDateTime(inc.opened_at)}</div>
                      <div className="text-[11px]">{formatRelativeTime(inc.opened_at)}</div>
                    </TableCell>
                    <TableCell className="text-right">
                      <Button variant="ghost" size="sm">
                        {t("common.open")}
                        <ExternalLink className="h-3.5 w-3.5" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <Pagination
              page={incidentsQuery.data?.page ?? page}
              pageSize={incidentsQuery.data?.page_size ?? pageSize}
              total={incidentsQuery.data?.total ?? 0}
              pages={incidentsQuery.data?.pages ?? 1}
              onPageChange={setPage}
              onPageSizeChange={(sz) => {
                setPageSize(sz);
                setPage(1);
              }}
            />
          </>
        )}
      </Card>

      {/* Create Incident Modal */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>{t("incidents.modal.title")}</DialogTitle>
            <DialogDescription>{t("incidents.modal.desc")}</DialogDescription>
          </DialogHeader>

          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="inc-title">{t("incidents.modal.fieldTitle")}</Label>
              <Input
                id="inc-title"
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="inc-desc">{t("incidents.modal.fieldDesc")}</Label>
              <Textarea
                id="inc-desc"
                rows={3}
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="inc-sev">{t("incidents.modal.fieldSeverity")}</Label>
                <Select
                  id="inc-sev"
                  value={newSev}
                  onChange={(e) => setNewSev(e.target.value as Severity)}
                >
                  {SEVERITIES.map((s) => (
                    <option key={s} value={s}>
                      {getSeverityLabel(s, language)}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="inc-user">{t("incidents.modal.fieldAssignee")}</Label>
                <Select
                  id="inc-user"
                  value={newAssignee}
                  onChange={(e) => setNewAssignee(e.target.value)}
                >
                  <option value="">{t("common.unassigned")}</option>
                  {userOptionsQuery.data?.map((u) => (
                    <option key={u.id} value={String(u.id)}>
                      {u.full_name}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            {canReadAlerts && (openAlertsQuery.data?.items ?? []).length > 0 && (
              <div className="space-y-1.5">
                <Label>{t("incidents.modal.linkAlerts")}</Label>
                <div className="max-h-36 space-y-1 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-2 dark:border-slate-800 dark:bg-slate-950">
                  {openAlertsQuery.data?.items.map((al) => {
                    const checked = selectedAlertIds.includes(al.id);
                    return (
                      <label
                        key={al.id}
                        className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 text-xs hover:bg-slate-100 dark:hover:bg-slate-900"
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleAlertLink(al.id)}
                          className="rounded border-slate-300 text-cyan-600 dark:border-slate-700 dark:bg-slate-900 dark:text-cyan-500"
                        />
                        <span className="font-mono text-cyan-700 dark:text-cyan-300">
                          ALR-{al.id}
                        </span>
                        <span className="truncate text-slate-700 dark:text-slate-300">
                          {al.title}
                        </span>
                      </label>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button onClick={() => createMutation.mutate()} isLoading={createMutation.isPending}>
              {t("incidents.modal.submit")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
