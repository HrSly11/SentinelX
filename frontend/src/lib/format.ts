import { format, formatDistanceToNow, isValid, parseISO } from "date-fns";
import { enUS, es } from "date-fns/locale";
import { getActiveLanguage } from "@/i18n/I18nContext";

function getDateFnsLocale() {
  return getActiveLanguage() === "en" ? enUS : es;
}

function toDate(value: string | Date | null | undefined): Date | null {
  if (!value) return null;
  const parsed = typeof value === "string" ? parseISO(value) : value;
  return isValid(parsed) ? parsed : null;
}

export function formatDateTime(value: string | Date | null | undefined, fallback = "—"): string {
  const date = toDate(value);
  if (!date) return fallback;
  const lang = getActiveLanguage();
  const pattern = lang === "en" ? "MMM dd, yyyy, HH:mm:ss" : "dd MMM yyyy, HH:mm:ss";
  return format(date, pattern, { locale: getDateFnsLocale() });
}

export function formatShortDateTime(
  value: string | Date | null | undefined,
  fallback = "—"
): string {
  const date = toDate(value);
  if (!date) return fallback;
  const lang = getActiveLanguage();
  const pattern = lang === "en" ? "MM/dd/yyyy HH:mm" : "dd/MM/yyyy HH:mm";
  return format(date, pattern, { locale: getDateFnsLocale() });
}

export function formatBucketDate(
  value: string | Date | null | undefined,
  showDate = false
): string {
  const date = toDate(value);
  if (!date) return typeof value === "string" ? value : "";
  const lang = getActiveLanguage();
  const pattern = showDate ? (lang === "en" ? "MMM dd HH:mm" : "dd MMM HH:mm") : "HH:mm";
  return format(date, pattern, { locale: getDateFnsLocale() });
}

export function formatRelativeTime(
  value: string | Date | null | undefined,
  fallback = "—"
): string {
  const date = toDate(value);
  if (!date) return fallback;
  return formatDistanceToNow(date, { addSuffix: true, locale: getDateFnsLocale() });
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) return "—";
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const scaled = bytes / Math.pow(1024, index);
  return `${scaled >= 10 || index === 0 ? scaled.toFixed(0) : scaled.toFixed(1)} ${units[index]}`;
}

export function formatDurationSeconds(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) {
    return getActiveLanguage() === "en" ? "In progress" : "En curso";
  }
  const total = Math.max(0, Math.round(seconds));
  if (total < 60) return `${total} s`;
  const mins = Math.floor(total / 60);
  const remSec = total % 60;
  if (mins < 60) return remSec > 0 ? `${mins} min ${remSec} s` : `${mins} min`;
  const hours = Math.floor(mins / 60);
  const remMin = mins % 60;
  return `${hours} h ${remMin} min`;
}

export function formatDurationMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || Number.isNaN(ms)) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "0";
  const locale = getActiveLanguage() === "en" ? "en-US" : "es-ES";
  return new Intl.NumberFormat(locale).format(value);
}

/**
 * Extracts a safe filename from an HTTP Content-Disposition header.
 * Supports RFC 5987 (filename*=UTF-8''...) and quoted/unquoted filename=...
 */
export function extractFilenameFromDisposition(
  contentDisposition: string | null | undefined,
  fallback = "reporte-sentinelx.bin"
): string {
  if (!contentDisposition) return fallback;

  const utf8Match = /filename\*\s*=\s*(?:UTF-8|utf-8)''([^;\r\n]+)/.exec(contentDisposition);
  if (utf8Match?.[1]) {
    try {
      const decoded = decodeURIComponent(utf8Match[1].trim().replace(/^["']|["']$/g, ""));
      if (decoded) return decoded;
    } catch {
      // Fall through to standard filename parsing
    }
  }

  const quotedMatch = /filename\s*=\s*"([^"]+)"/i.exec(contentDisposition);
  if (quotedMatch?.[1]?.trim()) {
    return quotedMatch[1].trim();
  }

  const plainMatch = /filename\s*=\s*([^;\r\n]+)/i.exec(contentDisposition);
  if (plainMatch?.[1]?.trim()) {
    return plainMatch[1].trim().replace(/^["']|["']$/g, "");
  }

  return fallback;
}

export function toIsoFromLocalInput(localValue: string): string | undefined {
  if (!localValue) return undefined;
  const parsed = new Date(localValue);
  if (Number.isNaN(parsed.getTime())) return undefined;
  return parsed.toISOString();
}

export function toLocalDateTimeInputValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
