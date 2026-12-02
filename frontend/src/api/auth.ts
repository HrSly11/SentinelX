import { apiClient, unwrapList } from "@/api/client";
import type {
  ChangePasswordRequest,
  LoginRequest,
  Page,
  PasswordResetConfirmPayload,
  PasswordResetRequestPayload,
  TokenResponse,
  UpdateMeRequest,
  UserMe,
  UserSession,
} from "@/types/api";

export async function login(payload: LoginRequest): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>("/auth/login", payload);
  return data;
}

export async function refreshSession(refreshToken: string): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>("/auth/refresh", {
    refresh_token: refreshToken,
  });
  return data;
}

export async function logout(refreshToken?: string | null): Promise<void> {
  await apiClient.post("/auth/logout", refreshToken ? { refresh_token: refreshToken } : {});
}

export async function getMe(): Promise<UserMe> {
  const { data } = await apiClient.get<UserMe>("/auth/me");
  return data;
}

export async function updateMe(payload: UpdateMeRequest): Promise<UserMe> {
  const { data } = await apiClient.put<UserMe>("/auth/me", payload);
  return data;
}

export async function changeMyPassword(payload: ChangePasswordRequest): Promise<void> {
  await apiClient.post("/auth/me/password", payload);
}

export async function requestPasswordReset(
  payload: PasswordResetRequestPayload
): Promise<{ message: string }> {
  const { data } = await apiClient.post<{ message: string }>("/auth/password-reset/request", payload);
  return data;
}

export async function confirmPasswordReset(payload: PasswordResetConfirmPayload): Promise<void> {
  await apiClient.post("/auth/password-reset/confirm", payload);
}

export async function listMySessions(): Promise<UserSession[]> {
  const { data } = await apiClient.get<UserSession[] | Page<UserSession>>("/auth/sessions");
  return unwrapList(data);
}

export async function revokeMySession(sessionId: number): Promise<void> {
  await apiClient.delete(`/auth/sessions/${sessionId}`);
}
