import { useI18n } from "@/i18n/I18nContext";
import { cn } from "@/lib/cn";
import {
  AUDIT_RESULT_LABELS,
  AUDIT_RESULT_STYLES,
  CASE_STATUS_LABELS,
  CASE_STATUS_STYLES,
  CORRELATION_STATUS_LABELS,
  CORRELATION_STATUS_STYLES,
  NOTIFICATION_STATUS_LABELS,
  NOTIFICATION_STATUS_STYLES,
  SERVICE_STATUS_LABELS,
  SERVICE_STATUS_STYLES,
  getAuditResultLabel,
  getCaseStatusLabel,
  getConnectionStatusLabel,
  getCorrelationStatusLabel,
  getNotificationStatusLabel,
  getOperationalStatusLabel,
  getServiceStatusLabel,
} from "@/lib/labels";
import type {
  AuditResult,
  CaseStatus,
  ConnectionStatus,
  CorrelationStatus,
  NotificationStatus,
  OperationalStatus,
  ServiceStatus,
} from "@/types/api";

export function CaseStatusBadge({
  status,
  className,
}: {
  status: CaseStatus | string;
  className?: string;
}) {
  const { language } = useI18n();
  const key = (status in CASE_STATUS_LABELS ? status : "new") as CaseStatus;
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        CASE_STATUS_STYLES[key],
        className
      )}
    >
      {getCaseStatusLabel(key, language)}
    </span>
  );
}

export function CorrelationStatusBadge({
  status,
  className,
}: {
  status: CorrelationStatus | string;
  className?: string;
}) {
  const { language } = useI18n();
  const key = (status in CORRELATION_STATUS_LABELS ? status : "new") as CorrelationStatus;
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        CORRELATION_STATUS_STYLES[key],
        className
      )}
    >
      {getCorrelationStatusLabel(key, language)}
    </span>
  );
}

export function ServiceStatusBadge({
  status,
  className,
}: {
  status: ServiceStatus | string;
  className?: string;
}) {
  const { language } = useI18n();
  const key = (status in SERVICE_STATUS_LABELS ? status : "not_configured") as ServiceStatus;
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        SERVICE_STATUS_STYLES[key],
        className
      )}
    >
      {getServiceStatusLabel(key, language)}
    </span>
  );
}

export function AuditResultBadge({ result }: { result: AuditResult | string }) {
  const { language } = useI18n();
  const key = (result in AUDIT_RESULT_LABELS ? result : "success") as AuditResult;
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        AUDIT_RESULT_STYLES[key]
      )}
    >
      {getAuditResultLabel(key, language)}
    </span>
  );
}

export function NotificationStatusBadge({ status }: { status: NotificationStatus | string }) {
  const { language } = useI18n();
  const key = (status in NOTIFICATION_STATUS_LABELS ? status : "pending") as NotificationStatus;
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        NOTIFICATION_STATUS_STYLES[key]
      )}
    >
      {getNotificationStatusLabel(key, language)}
    </span>
  );
}

export function ConnectionStatusBadge({ status }: { status: ConnectionStatus }) {
  const { language } = useI18n();
  const styles: Record<ConnectionStatus, string> = {
    connected:
      "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-300 dark:border-emerald-800/70",
    disconnected:
      "bg-slate-100 text-slate-600 border-slate-300 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700",
    error:
      "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/70 dark:text-rose-300 dark:border-rose-800/70",
    unknown:
      "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/60",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        styles[status]
      )}
    >
      {getConnectionStatusLabel(status, language)}
    </span>
  );
}

export function OperationalStatusBadge({ status }: { status: OperationalStatus }) {
  const { language } = useI18n();
  const styles: Record<OperationalStatus, string> = {
    active:
      "bg-cyan-50 text-cyan-800 border-cyan-200 dark:bg-cyan-950/70 dark:text-cyan-300 dark:border-cyan-800/70",
    inactive:
      "bg-slate-100 text-slate-600 border-slate-300 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700",
    maintenance:
      "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/70 dark:text-amber-300 dark:border-amber-800/70",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium",
        styles[status]
      )}
    >
      {getOperationalStatusLabel(status, language)}
    </span>
  );
}

export function RiskScoreBadge({ score }: { score: number }) {
  const tone =
    score >= 85
      ? "text-rose-700 border-rose-200 bg-rose-50 dark:text-rose-300 dark:border-rose-800/70 dark:bg-rose-950/60"
      : score >= 65
        ? "text-orange-700 border-orange-200 bg-orange-50 dark:text-orange-300 dark:border-orange-800/70 dark:bg-orange-950/60"
        : score >= 40
          ? "text-amber-800 border-amber-200 bg-amber-50 dark:text-amber-300 dark:border-amber-800/70 dark:bg-amber-950/60"
          : "text-sky-700 border-sky-200 bg-sky-50 dark:text-sky-300 dark:border-sky-800/70 dark:bg-sky-950/60";
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 font-mono text-xs font-semibold",
        tone
      )}
    >
      {Math.round(score)}/100
    </span>
  );
}
