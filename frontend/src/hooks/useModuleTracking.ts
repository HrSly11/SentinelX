import { useEffect, useRef } from "react";
import { useLocation } from "react-router-dom";
import { enterModuleSession } from "@/api/audit";
import { API_BASE_URL, getAccessToken } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";

const SEGMENT_TO_MODULE: Record<string, string> = {
  dashboard: "dashboard",
  events: "events",
  correlations: "correlations",
  rules: "rules",
  alerts: "alerts",
  incidents: "incidents",
  ai: "ai",
  iocs: "iocs",
  sources: "sources",
  reports: "reports",
  users: "users",
  roles: "roles",
  audit: "audit",
  sessions: "sessions",
  settings: "config",
  health: "health",
  notifications: "notifications",
  profile: "profile",
  help: "help",
};

function resolveModuleFromPathname(pathname: string): string | null {
  const firstSegment = pathname.split("/").filter(Boolean)[0];
  if (!firstSegment) return null;
  return SEGMENT_TO_MODULE[firstSegment] ?? null;
}

function sendExitBeacon(sessionId: number): void {
  const token = getAccessToken();
  if (!token) return;
  try {
    void fetch(`${API_BASE_URL}/audit/module-sessions/${sessionId}/exit`, {
      method: "POST",
      keepalive: true,
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
    }).catch(() => {
      // Ignore network errors during unload or background exit
    });
  } catch {
    // Ignore synchronous fetch failures in non-browser test environments
  }
}

export function useModuleTracking(): void {
  const { pathname } = useLocation();
  const { user } = useAuth();
  const activeSessionRef = useRef<{ id: number; module: string } | null>(null);

  const currentModule = resolveModuleFromPathname(pathname);

  useEffect(() => {
    if (!user || !currentModule) return;

    let cancelled = false;
    enterModuleSession(currentModule)
      .then((res) => {
        if (cancelled) {
          sendExitBeacon(res.id);
          return;
        }
        activeSessionRef.current = { id: res.id, module: currentModule };
      })
      .catch(() => {
        // Non-blocking audit telemetry
      });

    const handlePageHide = () => {
      if (activeSessionRef.current) {
        sendExitBeacon(activeSessionRef.current.id);
        activeSessionRef.current = null;
      }
    };

    window.addEventListener("pagehide", handlePageHide);

    return () => {
      cancelled = true;
      window.removeEventListener("pagehide", handlePageHide);
      if (activeSessionRef.current) {
        sendExitBeacon(activeSessionRef.current.id);
        activeSessionRef.current = null;
      }
    };
  }, [user, currentModule]);
}
