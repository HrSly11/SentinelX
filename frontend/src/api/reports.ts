import { apiClient, cleanParams, unwrapList } from "@/api/client";
import { extractFilenameFromDisposition } from "@/lib/format";
import type {
  GeneratedReport,
  GenerateReportRequest,
  Page,
  PageParams,
  ReportType,
} from "@/types/api";

export async function listReportTypes(): Promise<ReportType[]> {
  const { data } = await apiClient.get<ReportType[] | Page<ReportType>>("/reports/types");
  return unwrapList(data);
}

export async function generateReport(
  payload: GenerateReportRequest
): Promise<{ blob: Blob; filename: string }> {
  const cleanedFilters = cleanParams(payload.filters);
  const body: GenerateReportRequest = {
    report_type: payload.report_type,
    format: payload.format,
    date_from: payload.date_from,
    date_to: payload.date_to,
    ...(cleanedFilters ? { filters: cleanedFilters } : {}),
  };

  const response = await apiClient.post<Blob>("/reports/generate", body, {
    responseType: "blob",
  });

  const fallbackName = `sentinelx-${payload.report_type}.${payload.format}`;
  const disposition = response.headers["content-disposition"] as string | undefined;
  const filename = extractFilenameFromDisposition(disposition, fallbackName);
  return { blob: response.data, filename };
}

export async function listReportHistory(params?: PageParams): Promise<Page<GeneratedReport>> {
  const { data } = await apiClient.get<Page<GeneratedReport>>("/reports/history", {
    params: cleanParams(params),
  });
  return data;
}
