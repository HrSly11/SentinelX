import { apiClient, cleanParams } from "@/api/client";
import type {
  AiAnalysis,
  AiAnalysisListParams,
  AiStatus,
  AiTestResult,
  Page,
} from "@/types/api";

export async function getAiStatus(): Promise<AiStatus> {
  const { data } = await apiClient.get<AiStatus>("/ai/status");
  return data;
}

export async function listAiAnalyses(params?: AiAnalysisListParams): Promise<Page<AiAnalysis>> {
  const { data } = await apiClient.get<Page<AiAnalysis>>("/ai/analyses", {
    params: cleanParams(params),
  });
  return data;
}

export async function testAiConnectivity(prompt?: string): Promise<AiTestResult> {
  const { data } = await apiClient.post<AiTestResult>(
    "/ai/test",
    prompt && prompt.trim() ? { prompt: prompt.trim() } : {}
  );
  return data;
}
