import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink, RotateCcw, Search, Siren } from "lucide-react";
import { listAlerts } from "@/api/cases";
import { listUserOptions } from "@/api/users";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { CaseStatusBadge, RiskScoreBadge } from "@/components/common/StatusBadge";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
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
import { useI18n } from "@/i18n/I18nContext";
import { formatRelativeTime, formatShortDateTime, toIsoFromLocalInput } from "@/lib/format";
import { getCaseStatusLabel, getSeverityLabel } from "@/lib/labels";
import { CASE_STATUSES, SEVERITIES, type CaseStatus, type Severity } from "@/types/api";

export function AlertsPage() {
  const { language, t } = useI18n();
  const navigate = useNavigate();

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<CaseStatus | "">("");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [assignedToId, setAssignedToId] = useState<string>("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const userOptionsQuery = useQuery({
    queryKey: ["users", "options"],
    queryFn: listUserOptions,
  });

  const alertsQuery = useQuery({
    queryKey: [
      "alerts",
      { page, pageSize, search, status, severity, assignedToId, dateFrom, dateTo },
    ],
    queryFn: () =>
      listAlerts({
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

  const resetFilters = () => {
    setSearch("");
    setStatus("");
    setSeverity("");
    setAssignedToId("");
    setDateFrom("");
    setDateTo("");
    setPage(1);
  };

  return (
    <div className="space-y-6">
      <PageHeader title={t("alerts.title")} description={t("alerts.description")} />

      {/* Filter bar */}
      <Card className="p-4 space-y-3">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 dark:text-slate-500" />
            <Input
              placeholder={t("alerts.searchPlaceholder")}
              className="pl-9"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <Select
            aria-label={t("alerts.col.status")}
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
            aria-label={t("dashboard.severity")}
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
            aria-label={t("alerts.col.assignee")}
            value={assignedToId}
            onChange={(e) => {
              setAssignedToId(e.target.value);
              setPage(1);
            }}
          >
            <option value="">{t("common.anyAssignee")}</option>
            {userOptionsQuery.data?.map((u) => (
              <option key={u.id} value={String(u.id)}>
                {u.full_name} (@{u.username})
              </option>
            ))}
          </Select>
        </div>

        <div className="grid gap-3 border-t border-slate-200 pt-3 dark:border-slate-800/70 sm:grid-cols-3">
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
            <Button type="button" variant="ghost" size="sm" onClick={resetFilters}>
              <RotateCcw className="h-3.5 w-3.5" />
              {t("common.clearFilters")}
            </Button>
          </div>
        </div>
      </Card>

      {/* Alerts table */}
      <Card>
        {alertsQuery.isLoading ? (
          <TableSkeleton rows={6} />
        ) : alertsQuery.isError ? (
          <div className="p-4">
            <ErrorState error={alertsQuery.error} onRetry={() => void alertsQuery.refetch()} />
          </div>
        ) : (alertsQuery.data?.items ?? []).length === 0 ? (
          <EmptyState
            icon={<Siren className="h-5 w-5" />}
            title={t("alerts.emptyTitle")}
            description={t("alerts.emptyDesc")}
          />
        ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("alerts.col.alert")}</TableHead>
                  <TableHead>{t("alerts.col.title")}</TableHead>
                  <TableHead>{t("alerts.col.severityRisk")}</TableHead>
                  <TableHead>{t("alerts.col.status")}</TableHead>
                  <TableHead>{t("alerts.col.assignee")}</TableHead>
                  <TableHead>{t("alerts.col.links")}</TableHead>
                  <TableHead>{t("alerts.col.created")}</TableHead>
                  <TableHead className="text-right">{t("alerts.col.action")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {alertsQuery.data?.items.map((alert) => (
                  <TableRow
                    key={alert.id}
                    className="cursor-pointer"
                    onClick={() => navigate(`/alerts/${alert.id}`)}
                  >
                    <TableCell className="font-mono text-xs font-semibold text-cyan-700 dark:text-cyan-300">
                      ALR-{alert.id}
                    </TableCell>
                    <TableCell className="max-w-sm">
                      <div className="truncate font-medium text-slate-900 dark:text-slate-100">
                        {alert.title}
                      </div>
                      <div className="truncate text-xs text-slate-500 dark:text-slate-400">
                        {alert.description}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center gap-1.5">
                        <SeverityBadge severity={alert.severity} />
                        <RiskScoreBadge score={alert.risk_score} />
                      </div>
                    </TableCell>
                    <TableCell>
                      <CaseStatusBadge status={alert.status} />
                    </TableCell>
                    <TableCell className="text-xs text-slate-700 dark:text-slate-300">
                      {alert.assigned_to ? alert.assigned_to.full_name : t("common.unassigned")}
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-wrap gap-1">
                        {alert.correlation_id && (
                          <Badge className="font-mono text-[10px]">
                            CORR-{alert.correlation_id}
                          </Badge>
                        )}
                        {alert.incident_ids.map((incId) => (
                          <Badge
                            key={incId}
                            className="border-orange-200 bg-orange-50 font-mono text-[10px] text-orange-700 dark:border-orange-800/70 dark:bg-orange-950/50 dark:text-orange-300"
                          >
                            INC #{incId}
                          </Badge>
                        ))}
                      </div>
                    </TableCell>
                    <TableCell className="text-xs text-slate-500 dark:text-slate-400">
                      <div>{formatShortDateTime(alert.created_at)}</div>
                      <div className="text-[11px]">{formatRelativeTime(alert.created_at)}</div>
                    </TableCell>
                    <TableCell className="text-right">
                      <Button variant="ghost" size="sm">
                        {t("alerts.attend")}
                        <ExternalLink className="h-3.5 w-3.5" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <Pagination
              page={alertsQuery.data?.page ?? page}
              pageSize={alertsQuery.data?.page_size ?? pageSize}
              total={alertsQuery.data?.total ?? 0}
              pages={alertsQuery.data?.pages ?? 1}
              onPageChange={setPage}
              onPageSizeChange={(sz) => {
                setPageSize(sz);
                setPage(1);
              }}
            />
          </>
        )}
      </Card>
    </div>
  );
}
