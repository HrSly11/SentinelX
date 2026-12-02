import axios, { type AxiosError, type InternalAxiosRequestConfig } from "axios";
import type { Page, TokenResponse } from "@/types/api";

export const API_BASE_URL: string = import.meta.env.VITE_API_URL ?? "/api/v1";

const REFRESH_STORAGE_KEY = "sentinelx.refresh_token";

let accessTokenMemory: string | null = null;
let onAuthClearedListener: (() => void) | null = null;

export function getAccessToken(): string | null {
  return accessTokenMemory;
}

export function setAccessToken(token: string | null): void {
  accessTokenMemory = token;
}

export function getRefreshToken(): string | null {
  try {
    return window.sessionStorage.getItem(REFRESH_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setRefreshToken(token: string | null): void {
  try {
    if (token) {
      window.sessionStorage.setItem(REFRESH_STORAGE_KEY, token);
    } else {
      window.sessionStorage.removeItem(REFRESH_STORAGE_KEY);
    }
  } catch {
    // Ignore storage access errors in restricted contexts
  }
}

export function setTokens(accessToken: string, refreshToken: string): void {
  setAccessToken(accessToken);
  setRefreshToken(refreshToken);
}

export function clearAuthTokens(notify = false): void {
  accessTokenMemory = null;
  setRefreshToken(null);
  if (notify && onAuthClearedListener) {
    onAuthClearedListener();
  }
}

export function registerAuthClearedListener(listener: (() => void) | null): void {
  onAuthClearedListener = listener;
}

export function cleanParams<T extends object>(params?: T): Record<string, unknown> | undefined {
  if (!params) return undefined;
  const cleaned: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      cleaned[key] = value;
    }
  }
  return Object.keys(cleaned).length > 0 ? cleaned : undefined;
}

export function unwrapList<T>(data: T[] | Page<T>): T[] {
  return Array.isArray(data) ? data : data.items;
}

interface RetryableConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let isRefreshing = false;
let pendingQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}> = [];

function resolveQueue(error: unknown, token: string | null = null): void {
  const queue = pendingQueue;
  pendingQueue = [];
  for (const item of queue) {
    if (error || !token) {
      item.reject(error);
    } else {
      item.resolve(token);
    }
  }
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetryableConfig | undefined;
    const status = error.response?.status;
    const url = originalRequest?.url ?? "";

    const isAuthBypassEndpoint =
      url.includes("/auth/login") ||
      url.includes("/auth/refresh") ||
      url.includes("/auth/password-reset") ||
      url.includes("/auth/me/password");

    if (!originalRequest || status !== 401 || originalRequest._retry || isAuthBypassEndpoint) {
      return Promise.reject(error);
    }

    const storedRefresh = getRefreshToken();
    if (!storedRefresh) {
      clearAuthTokens(true);
      return Promise.reject(error);
    }

    if (isRefreshing) {
      return new Promise<string>((resolve, reject) => {
        pendingQueue.push({ resolve, reject });
      }).then((newToken) => {
        originalRequest._retry = true;
        originalRequest.headers.Authorization = `Bearer ${newToken}`;
        return apiClient(originalRequest);
      });
    }

    originalRequest._retry = true;
    isRefreshing = true;

    try {
      const { data } = await axios.post<TokenResponse>(
        `${API_BASE_URL}/auth/refresh`,
        { refresh_token: storedRefresh },
        { headers: { "Content-Type": "application/json" } }
      );
      setTokens(data.access_token, data.refresh_token);
      resolveQueue(null, data.access_token);
      originalRequest.headers.Authorization = `Bearer ${data.access_token}`;
      return apiClient(originalRequest);
    } catch (refreshError) {
      resolveQueue(refreshError, null);
      clearAuthTokens(true);
      return Promise.reject(refreshError);
    } finally {
      isRefreshing = false;
    }
  }
);
