import { apiClient, cleanParams, unwrapList } from "@/api/client";
import type {
  AiAnalysis,
  Correlation,
  CorrelationDetail,
  CorrelationListParams,
  CorrelationRule,
  CorrelationRuleUpsert,
  CorrelationRun,
  CorrelationStatus,
  Page,
  PageParams,
} from "@/types/api";

export async function listCorrelations(params?: CorrelationListParams): Promise<Page<Correlation>> {
  const { data } = await apiClient.get<Page<Correlation>>("/correlations", {
    params: cleanParams(params),
  });
  return data;
}

export async function getCorrelation(id: number): Promise<CorrelationDetail> {
  const { data } = await apiClient.get<CorrelationDetail>(`/correlations/${id}`);
  return data;
}

export async function updateCorrelationStatus(
  id: number,
  status: CorrelationStatus
): Promise<Correlation> {
  const { data } = await apiClient.patch<Correlation>(`/correlations/${id}`, { status });
  return data;
}

export async function runCorrelation(windowMinutes?: number): Promise<CorrelationRun> {
  const { data } = await apiClient.post<CorrelationRun>(
    "/correlations/run",
    windowMinutes ? { window_minutes: windowMinutes } : {}
  );
  return data;
}

export async function listCorrelationRuns(params?: PageParams): Promise<Page<CorrelationRun>> {
  const { data } = await apiClient.get<Page<CorrelationRun>>("/correlations/runs", {
    params: cleanParams(params),
  });
  return data;
}

export async function analyzeCorrelation(id: number): Promise<AiAnalysis> {
  const { data } = await apiClient.post<AiAnalysis>(`/correlations/${id}/analyze`);
  return data;
}

export async function listCorrelationRules(): Promise<CorrelationRule[]> {
  const { data } = await apiClient.get<CorrelationRule[] | Page<CorrelationRule>>(
    "/correlation-rules"
  );
  return unwrapList(data);
}

export async function getCorrelationRule(id: number): Promise<CorrelationRule> {
  const { data } = await apiClient.get<CorrelationRule>(`/correlation-rules/${id}`);
  return data;
}

export async function createCorrelationRule(
  payload: CorrelationRuleUpsert
): Promise<CorrelationRule> {
  const { data } = await apiClient.post<CorrelationRule>("/correlation-rules", payload);
  return data;
}

export async function updateCorrelationRule(
  id: number,
  payload: CorrelationRuleUpsert
): Promise<CorrelationRule> {
  const { data } = await apiClient.put<CorrelationRule>(`/correlation-rules/${id}`, payload);
  return data;
}

export async function deleteCorrelationRule(id: number): Promise<void> {
  await apiClient.delete(`/correlation-rules/${id}`);
}

export async function toggleCorrelationRule(id: number): Promise<CorrelationRule> {
  const { data } = await apiClient.patch<CorrelationRule>(`/correlation-rules/${id}/toggle`);
  return data;
}
