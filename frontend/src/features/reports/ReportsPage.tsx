import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { toast } from "sonner";
import { generateReport, listReportHistory, listReportTypes } from "@/api/reports";
import { usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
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
import { getBlobErrorMessage } from "@/lib/errors";
import {
  formatBytes,
  formatDateTime,
  toIsoFromLocalInput,
  toLocalDateTimeInputValue,
} from "@/lib/format";
import { getCaseStatusLabel, getSeverityLabel, getSourceTypeLabel } from "@/lib/labels";
import {
  CASE_STATUSES,
  REPORT_FORMATS,
  SEVERITIES,
  SOURCE_TYPES,
  type CaseStatus,
  type ReportFormat,
  type Severity,
  type SourceType,
} from "@/types/api";

export function ReportsPage() {
  const { language, t } = useI18n();
  const canGenerate = usePermission("reports:generate");
  const queryClient = useQueryClient();

  const [reportType, setReportType] = useState("executive_summary");
  const [format, setFormat] = useState<ReportFormat>("pdf");
  const [dateFrom, setDateFrom] = useState(() =>
    toLocalDateTimeInputValue(new Date(Date.now() - 7 * 24 * 3600 * 1000))
  );
  const [dateTo, setDateTo] = useState(() => toLocalDateTimeInputValue(new Date()));
  const [sourceType, setSourceType] = useState<SourceType | "">("");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [status, setStatus] = useState<CaseStatus | "">("");

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);

  const typesQuery = useQuery({
    queryKey: ["reports", "types"],
    queryFn: listReportTypes,
  });

  const historyQuery = useQuery({
    queryKey: ["reports", "history", { page, pageSize }],
    queryFn: () => listReportHistory({ page, page_size: pageSize }),
  });

  useEffect(() => {
    if (typesQuery.data && typesQuery.data.length > 0) {
      const exists = typesQuery.data.some((t) => t.key === reportType);
      if (!exists) setReportType(typesQuery.data[0].key);
    }
  }, [typesQuery.data, reportType]);

  const groupedTypes = useMemo(() => {
    const items = typesQuery.data ?? [];
    return {
      operational: items.filter((t) => t.category === "operational"),
      executive: items.filter((t) => t.category === "executive"),
    };
  }, [typesQuery.data]);

  const selectedMeta = useMemo(
    () => (typesQuery.data ?? []).find((t) => t.key === reportType),
    [typesQuery.data, reportType]
  );

  const reportNameByKey = useMemo(
    () => new Map((typesQuery.data ?? []).map((t) => [t.key, t.name])),
    [typesQuery.data]
  );

  const applyPreset = (days: number) => {
    const now = new Date();
    const from = new Date(now.getTime() - days * 24 * 3600 * 1000);
    setDateFrom(toLocalDateTimeInputValue(from));
    setDateTo(toLocalDateTimeInputValue(now));
  };

  const generateMutation = useMutation({
    mutationFn: async () => {
      const fromIso = toIsoFromLocalInput(dateFrom);
      const toIso = toIsoFromLocalInput(dateTo);
      if (!fromIso || !toIso) {
        throw new Error("Seleccione un rango de fechas válido.");
      }
      return generateReport({
        report_type: reportType,
        format,
        date_from: fromIso,
        date_to: toIso,
        filters: {
          source_type: sourceType || undefined,
          severity: severity || undefined,
          status: status || undefined,
        },
      });
    },
    onSuccess: ({ blob, filename }) => {
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.URL.revokeObjectURL(url);
      void queryClient.invalidateQueries({ queryKey: ["reports", "history"] });
      toast.success(`Reporte "${filename}" generado y descargado.`);
    },
    onError: async (err) => {
      const msg = await getBlobErrorMessage(err);
      toast.error(msg);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader title={t("reports.title")} description={t("reports.description")} />

      {canGenerate && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
              {t("reports.configTitle")}
            </CardTitle>
            <CardDescription>{t("reports.configDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 lg:grid-cols-3">
              <div className="space-y-1.5 lg:col-span-2">
                <Label htmlFor="rep-type">{t("reports.template")}</Label>
                <Select
                  id="rep-type"
                  value={reportType}
                  onChange={(e) => setReportType(e.target.value)}
                >
                  {groupedTypes.executive.length > 0 && (
                    <optgroup label={language === "en" ? "Executive Reports" : "Reportes Ejecutivos / Gerenciales"}>
                      {groupedTypes.executive.map((rt) => (
                        <option key={rt.key} value={rt.key}>
                          {rt.name}
                        </option>
                      ))}
                    </optgroup>
                  )}
                  {groupedTypes.operational.length > 0 && (
                    <optgroup label={language === "en" ? "Operational SOC Reports" : "Reportes Operacionales SOC"}>
                      {groupedTypes.operational.map((rt) => (
                        <option key={rt.key} value={rt.key}>
                          {rt.name}
                        </option>
                      ))}
                    </optgroup>
                  )}
                </Select>
                {selectedMeta && (
                  <p className="text-xs text-slate-600 dark:text-slate-400">
                    <span className="font-medium text-cyan-700 dark:text-cyan-300">
                      [{selectedMeta.category === "executive" ? (language === "en" ? "Executive" : "Gerencial") : (language === "en" ? "Operational" : "Operacional")}]
                    </span>{" "}
                    {selectedMeta.description}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label>{t("reports.format")}</Label>
                <div className="grid grid-cols-3 gap-2">
                  {REPORT_FORMATS.map((fmt) => (
                    <button
                      key={fmt}
                      type="button"
                      onClick={() => setFormat(fmt)}
                      className={`rounded-lg border py-2 font-mono text-xs font-semibold uppercase transition ${
                        format === fmt
                          ? "border-cyan-500 bg-cyan-50 text-cyan-800 dark:bg-cyan-950/60 dark:text-cyan-300"
                          : "border-slate-300 bg-slate-50 text-slate-600 hover:border-slate-400 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400 dark:hover:border-slate-700"
                      }`}
                    >
                      {fmt}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="grid gap-4 border-t border-slate-200 pt-4 dark:border-slate-800/80 sm:grid-cols-2 lg:grid-cols-5">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Label htmlFor="rep-from">{t("common.from")}</Label>
                  <div className="flex gap-1 text-[11px]">
                    <button
                      type="button"
                      onClick={() => applyPreset(1)}
                      className="text-cyan-700 hover:underline dark:text-cyan-400"
                    >
                      24h
                    </button>
                    <span>·</span>
                    <button
                      type="button"
                      onClick={() => applyPreset(7)}
                      className="text-cyan-700 hover:underline dark:text-cyan-400"
                    >
                      7d
                    </button>
                    <span>·</span>
                    <button
                      type="button"
                      onClick={() => applyPreset(30)}
                      className="text-cyan-700 hover:underline dark:text-cyan-400"
                    >
                      30d
                    </button>
                  </div>
                </div>
                <Input
                  id="rep-from"
                  type="datetime-local"
                  value={dateFrom}
                  onChange={(e) => setDateFrom(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rep-to">{t("common.to")}</Label>
                <Input
                  id="rep-to"
                  type="datetime-local"
                  value={dateTo}
                  onChange={(e) => setDateTo(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rep-src">{t("dashboard.sourceType")}</Label>
                <Select
                  id="rep-src"
                  value={sourceType}
                  onChange={(e) => setSourceType(e.target.value as SourceType | "")}
                >
                  <option value="">{t("common.allSources")}</option>
                  {SOURCE_TYPES.map((st) => (
                    <option key={st} value={st}>
                      {getSourceTypeLabel(st, language)}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rep-sev">{t("dashboard.severity")}</Label>
                <Select
                  id="rep-sev"
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value as Severity | "")}
                >
                  <option value="">{t("common.allSeverities")}</option>
                  {SEVERITIES.map((s) => (
                    <option key={s} value={s}>
                      {getSeverityLabel(s, language)}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rep-status">{t("dashboard.caseStatus")}</Label>
                <Select
                  id="rep-status"
                  value={status}
                  onChange={(e) => setStatus(e.target.value as CaseStatus | "")}
                >
                  <option value="">{t("common.allStatuses")}</option>
                  {CASE_STATUSES.map((cs) => (
                    <option key={cs} value={cs}>
                      {getCaseStatusLabel(cs, language)}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="flex justify-end pt-1">
              <Button onClick={() => generateMutation.mutate()} isLoading={generateMutation.isPending}>
                <Download className="h-4 w-4" />
                {t("reports.generate", { format: format.toUpperCase() })}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Report History */}
      <Card>
        <CardHeader>
          <CardTitle>{t("reports.historyTitle")}</CardTitle>
          <CardDescription>{t("reports.historyDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          {historyQuery.isLoading ? (
            <TableSkeleton rows={5} />
          ) : historyQuery.isError ? (
            <div className="p-4">
              <ErrorState error={historyQuery.error} onRetry={() => void historyQuery.refetch()} />
            </div>
          ) : (historyQuery.data?.items ?? []).length === 0 ? (
            <EmptyState
              icon={<FileSpreadsheet className="h-5 w-5" />}
              title={t("reports.emptyHistory")}
            />
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("reports.col.file")}</TableHead>
                    <TableHead>{t("reports.col.type")}</TableHead>
                    <TableHead>{t("reports.col.format")}</TableHead>
                    <TableHead>{t("reports.col.size")}</TableHead>
                    <TableHead>{t("reports.col.author")}</TableHead>
                    <TableHead>{t("reports.col.date")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {historyQuery.data?.items.map((rep) => (
                    <TableRow key={rep.id}>
                      <TableCell className="font-mono text-xs text-cyan-700 dark:text-cyan-300">
                        {rep.file_name}
                      </TableCell>
                      <TableCell className="text-xs text-slate-800 dark:text-slate-200">
                        {reportNameByKey.get(rep.report_type) ?? rep.report_type}
                      </TableCell>
                      <TableCell>
                        <Badge className="font-mono uppercase">{rep.format}</Badge>
                      </TableCell>
                      <TableCell className="font-mono text-xs text-slate-700 dark:text-slate-300">
                        {formatBytes(rep.size_bytes)}
                      </TableCell>
                      <TableCell className="text-xs text-slate-700 dark:text-slate-300">
                        {rep.generated_by ? rep.generated_by.full_name : t("common.system")}
                      </TableCell>
                      <TableCell className="font-mono text-xs text-slate-500 dark:text-slate-400">
                        {formatDateTime(rep.created_at)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <Pagination
                page={historyQuery.data?.page ?? page}
                pageSize={historyQuery.data?.page_size ?? pageSize}
                total={historyQuery.data?.total ?? 0}
                pages={historyQuery.data?.pages ?? 1}
                onPageChange={setPage}
                onPageSizeChange={(sz) => {
                  setPageSize(sz);
                  setPage(1);
                }}
              />
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
