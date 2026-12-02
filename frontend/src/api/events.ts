import { apiClient, cleanParams } from "@/api/client";
import type {
  EventListParams,
  EventStats,
  IngestResult,
  Page,
  SecurityEvent,
  SecurityEventDetail,
  SimulateRequest,
} from "@/types/api";

export async function listEvents(params?: EventListParams): Promise<Page<SecurityEvent>> {
  const { data } = await apiClient.get<Page<SecurityEvent>>("/events", {
    params: cleanParams(params),
  });
  return data;
}

export async function getEvent(id: number): Promise<SecurityEventDetail> {
  const { data } = await apiClient.get<SecurityEventDetail>(`/events/${id}`);
  return data;
}

export async function getEventStats(params?: {
  date_from?: string;
  date_to?: string;
}): Promise<EventStats> {
  const { data } = await apiClient.get<EventStats>("/events/stats", {
    params: cleanParams(params),
  });
  return data;
}

export async function ingestEvents(payload: {
  source_id: number;
  events: Record<string, unknown>[];
}): Promise<IngestResult> {
  const { data } = await apiClient.post<IngestResult>("/events", payload);
  return data;
}

export async function simulateEvents(payload: SimulateRequest): Promise<IngestResult> {
  const { data } = await apiClient.post<IngestResult>("/events/simulate", payload);
  return data;
}
