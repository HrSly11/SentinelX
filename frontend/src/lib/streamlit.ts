import { recordClientAuditEvent } from "@/api/audit";
import type { ClientAuditModule, Language } from "@/types/api";

export const STREAMLIT_BASE_URL: string = (
  import.meta.env.VITE_STREAMLIT_URL || "http://localhost:8501"
).replace(/\/+$/, "");

export function getStreamlitUrl(language: Language): string {
  const separator = STREAMLIT_BASE_URL.includes("?") ? "&" : "?";
  return `${STREAMLIT_BASE_URL}${separator}lang=${language}`;
}

export function openStreamlitAiEngine(
  language: Language,
  module: ClientAuditModule = "ui",
  trigger = "header_link"
): string {
  const url = getStreamlitUrl(language);
  void recordClientAuditEvent({
    action: "ai_engine_open",
    module,
    details: { url, language, trigger },
  });
  if (typeof window !== "undefined") {
    window.open(url, "_blank", "noopener,noreferrer");
  }
  return url;
}
