import { apiClient, cleanParams } from "@/api/client";
import type {
  Alert,
  AlertDetail,
  AlertPatchRequest,
  CaseListParams,
  CreateIncidentFromAlertRequest,
  CreateIncidentRequest,
  Incident,
  IncidentActionRequest,
  IncidentDetail,
  IncidentPatchRequest,
  Page,
} from "@/types/api";

export async function listAlerts(params?: CaseListParams): Promise<Page<Alert>> {
  const { data } = await apiClient.get<Page<Alert>>("/alerts", { params: cleanParams(params) });
  return data;
}

export async function getAlert(id: number): Promise<AlertDetail> {
  const { data } = await apiClient.get<AlertDetail>(`/alerts/${id}`);
  return data;
}

export async function patchAlert(id: number, payload: AlertPatchRequest): Promise<Alert> {
  const { data } = await apiClient.patch<Alert>(`/alerts/${id}`, payload);
  return data;
}

export async function addAlertComment(id: number, comment: string): Promise<void> {
  await apiClient.post(`/alerts/${id}/comments`, { comment });
}

export async function escalateAlertToIncident(
  id: number,
  payload: CreateIncidentFromAlertRequest
): Promise<Incident> {
  const { data } = await apiClient.post<Incident>(`/alerts/${id}/incident`, payload);
  return data;
}

export async function listIncidents(params?: CaseListParams): Promise<Page<Incident>> {
  const { data } = await apiClient.get<Page<Incident>>("/incidents", {
    params: cleanParams(params),
  });
  return data;
}

export async function createIncident(payload: CreateIncidentRequest): Promise<Incident> {
  const { data } = await apiClient.post<Incident>("/incidents", payload);
  return data;
}

export async function getIncident(id: number): Promise<IncidentDetail> {
  const { data } = await apiClient.get<IncidentDetail>(`/incidents/${id}`);
  return data;
}

export async function patchIncident(
  id: number,
  payload: IncidentPatchRequest
): Promise<Incident> {
  const { data } = await apiClient.patch<Incident>(`/incidents/${id}`, payload);
  return data;
}

export async function addIncidentAction(
  id: number,
  payload: IncidentActionRequest
): Promise<void> {
  await apiClient.post(`/incidents/${id}/actions`, payload);
}
