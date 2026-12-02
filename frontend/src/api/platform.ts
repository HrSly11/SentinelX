import { apiClient, cleanParams, unwrapList } from "@/api/client";
import type {
  AdminSession,
  ConfigItem,
  HealthStatus,
  Ioc,
  IocListParams,
  IocUpsertRequest,
  JMeterSummary,
  MyNotificationParams,
  Notification,
  NotificationListParams,
  Page,
  ServiceHealth,
  SlackTestResult,
} from "@/types/api";

export async function listMyNotifications(
  params?: MyNotificationParams
): Promise<Page<Notification>> {
  const { data } = await apiClient.get<Page<Notification>>("/notifications/me", {
    params: cleanParams(params),
  });
  return data;
}

export async function getUnreadNotificationsCount(): Promise<{ count: number }> {
  const { data } = await apiClient.get<{ count: number }>("/notifications/me/unread-count");
  return data;
}

export async function markNotificationRead(id: number): Promise<void> {
  await apiClient.patch(`/notifications/${id}/read`);
}

export async function markAllNotificationsRead(): Promise<void> {
  await apiClient.post("/notifications/read-all");
}

export async function listAllNotifications(
  params?: NotificationListParams
): Promise<Page<Notification>> {
  const { data } = await apiClient.get<Page<Notification>>("/notifications", {
    params: cleanParams(params),
  });
  return data;
}

export async function testSlackNotification(): Promise<SlackTestResult> {
  const { data } = await apiClient.post<SlackTestResult>("/notifications/test-slack");
  return data;
}

export async function listConfig(): Promise<ConfigItem[]> {
  const { data } = await apiClient.get<ConfigItem[] | Page<ConfigItem>>("/config");
  return unwrapList(data);
}

export async function updateConfigKey(key: string, value: unknown): Promise<ConfigItem> {
  const { data } = await apiClient.put<ConfigItem>(`/config/${encodeURIComponent(key)}`, {
    value,
  });
  return data;
}

export async function listIocs(params?: IocListParams): Promise<Page<Ioc>> {
  const { data } = await apiClient.get<Page<Ioc>>("/iocs", { params: cleanParams(params) });
  return data;
}

export async function createIoc(payload: IocUpsertRequest): Promise<Ioc> {
  const { data } = await apiClient.post<Ioc>("/iocs", payload);
  return data;
}

export async function updateIoc(id: number, payload: IocUpsertRequest): Promise<Ioc> {
  const { data } = await apiClient.put<Ioc>(`/iocs/${id}`, payload);
  return data;
}

export async function deleteIoc(id: number): Promise<void> {
  await apiClient.delete(`/iocs/${id}`);
}

export async function getHealth(): Promise<HealthStatus> {
  const { data } = await apiClient.get<HealthStatus>("/health");
  return data;
}

export async function listServicesHealth(): Promise<ServiceHealth[]> {
  const { data } = await apiClient.get<ServiceHealth[] | Page<ServiceHealth>>("/health/services");
  return unwrapList(data);
}

export async function getJMeterSummary(): Promise<JMeterSummary> {
  const { data } = await apiClient.get<JMeterSummary>("/health/jmeter");
  return data;
}

export async function listAdminSessions(): Promise<AdminSession[]> {
  const { data } = await apiClient.get<AdminSession[] | Page<AdminSession>>("/admin/sessions");
  return unwrapList(data);
}

export async function revokeAdminSession(id: number): Promise<void> {
  await apiClient.delete(`/admin/sessions/${id}`);
}
