import { apiClient, cleanParams } from "@/api/client";
import type {
  Page,
  Source,
  SourceListParams,
  SourceTestResult,
  SourceUpsertRequest,
  SourceWithKey,
} from "@/types/api";

export async function listSources(params?: SourceListParams): Promise<Page<Source>> {
  const { data } = await apiClient.get<Page<Source>>("/sources", { params: cleanParams(params) });
  return data;
}

export async function createSource(payload: SourceUpsertRequest): Promise<SourceWithKey> {
  const { data } = await apiClient.post<SourceWithKey>("/sources", payload);
  return data;
}

export async function getSource(id: number): Promise<Source> {
  const { data } = await apiClient.get<Source>(`/sources/${id}`);
  return data;
}

export async function updateSource(id: number, payload: SourceUpsertRequest): Promise<Source> {
  const { data } = await apiClient.put<Source>(`/sources/${id}`, payload);
  return data;
}

export async function deleteSource(id: number): Promise<void> {
  await apiClient.delete(`/sources/${id}`);
}

export async function rotateSourceKey(id: number): Promise<SourceWithKey> {
  const { data } = await apiClient.post<SourceWithKey>(`/sources/${id}/rotate-key`);
  return data;
}

export async function testSourceConnection(id: number): Promise<SourceTestResult> {
  const { data } = await apiClient.post<SourceTestResult>(`/sources/${id}/test`);
  return data;
}
