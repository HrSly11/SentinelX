import axios from "axios";
import { getActiveLanguage } from "@/i18n/I18nContext";
import type { ApiErrorBody } from "@/types/api";

function formatValidationDetails(details: unknown): string | null {
  if (!Array.isArray(details) || details.length === 0) return null;
  const parts = details
    .map((item) => {
      if (typeof item === "string") return item;
      if (item && typeof item === "object") {
        const record = item as Record<string, unknown>;
        const field = Array.isArray(record.loc)
          ? record.loc.filter((seg) => seg !== "body" && seg !== "query").join(".")
          : typeof record.field === "string"
            ? record.field
            : "";
        const msg =
          typeof record.msg === "string"
            ? record.msg
            : typeof record.message === "string"
              ? record.message
              : "";
        if (field && msg) return `${field}: ${msg}`;
        if (msg) return msg;
      }
      return null;
    })
    .filter((entry): entry is string => Boolean(entry));
  return parts.length > 0 ? parts.join("; ") : null;
}

export function getErrorMessage(error: unknown, fallback?: string): string {
  const isEn = getActiveLanguage() === "en";
  const resolvedFallback =
    fallback ??
    (isEn
      ? "Could not complete the requested operation."
      : "No se pudo completar la operación solicitada.");

  if (axios.isAxiosError(error)) {
    const data = error.response?.data as ApiErrorBody | { detail?: string } | undefined;
    if (data && typeof data === "object" && "error" in data && data.error) {
      const base = data.error.message || resolvedFallback;
      const validationExtra =
        data.error.code === "validation_error" ? formatValidationDetails(data.error.details) : null;
      return validationExtra ? `${base} (${validationExtra})` : base;
    }
    if (data && typeof data === "object" && "detail" in data && typeof data.detail === "string") {
      return data.detail;
    }
    if (error.code === "ERR_NETWORK") {
      return isEn
        ? "Could not connect to the SentinelX server. Verify backend availability."
        : "No fue posible conectar con el servidor de SentinelX. Verifique la disponibilidad del backend.";
    }
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return resolvedFallback;
}

export async function getBlobErrorMessage(error: unknown, fallback?: string): Promise<string> {
  const isEn = getActiveLanguage() === "en";
  const resolvedFallback =
    fallback ??
    (isEn
      ? "Could not generate the requested report."
      : "No fue posible generar el reporte solicitado.");

  if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
    try {
      const text = await error.response.data.text();
      const parsed = JSON.parse(text) as ApiErrorBody;
      if (parsed?.error?.message) {
        return parsed.error.message;
      }
    } catch {
      // Ignore JSON parsing failure on non-JSON blobs
    }
  }
  return getErrorMessage(error, resolvedFallback);
}
