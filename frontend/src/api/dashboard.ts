import { apiClient, cleanParams } from "@/api/client";
import type { DashboardParams, DashboardSummary } from "@/types/api";

export async function getDashboardSummary(params?: DashboardParams): Promise<DashboardSummary> {
  const { data } = await apiClient.get<DashboardSummary>("/dashboard/summary", {
    params: cleanParams(params),
  });
  return data;
}
