import { apiClient, cleanParams, getAccessToken } from "@/api/client";
import { extractFilenameFromDisposition } from "@/lib/format";
import type {
  AuditExportCsvParams,
  AuditFilters,
  AuditLog,
  AuditLogParams,
  AuditVerifyResult,
  ClientAuditEventRequest,
  ClientAuditEventResponse,
  ModuleEnterResponse,
  ModuleExitResponse,
  ModuleSession,
  ModuleSessionParams,
  Page,
} from "@/types/api";

export async function listAuditLogs(params?: AuditLogParams): Promise<Page<AuditLog>> {
  const { data } = await apiClient.get<Page<AuditLog>>("/audit/logs", {
    params: cleanParams(params),
  });
  return data;
}

export async function getAuditFilters(): Promise<AuditFilters> {
  const { data } = await apiClient.get<AuditFilters>("/audit/logs/filters");
  return data;
}

export async function verifyAuditChain(): Promise<AuditVerifyResult> {
  const { data } = await apiClient.get<AuditVerifyResult>("/audit/verify");
  return data;
}

export async function enterModuleSession(module: string): Promise<ModuleEnterResponse> {
  const { data } = await apiClient.post<ModuleEnterResponse>("/audit/module-sessions/enter", {
    module,
  });
  return data;
}

export async function exitModuleSession(id: number): Promise<ModuleExitResponse> {
  const { data } = await apiClient.post<ModuleExitResponse>(`/audit/module-sessions/${id}/exit`);
  return data;
}

export async function listModuleSessions(
  params?: ModuleSessionParams
): Promise<Page<ModuleSession>> {
  const { data } = await apiClient.get<Page<ModuleSession>>("/audit/module-sessions", {
    params: cleanParams(params),
  });
  return data;
}

export async function recordClientAuditEvent(
  payload: ClientAuditEventRequest
): Promise<ClientAuditEventResponse | null> {
  if (!getAccessToken()) {
    return null;
  }
  try {
    const { data } = await apiClient.post<ClientAuditEventResponse>(
      "/audit/client-events",
      payload
    );
    return data;
  } catch {
    // Non-blocking best-effort UI telemetry
    return null;
  }
}

export async function exportAuditLogsCsv(
  params?: AuditExportCsvParams
): Promise<{ filename: string }> {
  const response = await apiClient.get<Blob>("/audit/logs/export.csv", {
    params: cleanParams(params),
    responseType: "blob",
  });
  const disposition = response.headers["content-disposition"] as string | undefined;
  const filename = extractFilenameFromDisposition(disposition, "sentinelx-audit-logs.csv");
  const blobUrl = window.URL.createObjectURL(response.data);
  const anchor = document.createElement("a");
  anchor.href = blobUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(blobUrl);
  return { filename };
}
