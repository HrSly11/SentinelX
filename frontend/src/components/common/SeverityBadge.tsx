import { useI18n } from "@/i18n/I18nContext";
import { cn } from "@/lib/cn";
import {
  SEVERITY_DOT_COLORS,
  SEVERITY_LABELS,
  SEVERITY_STYLES,
  getSeverityLabel,
} from "@/lib/labels";
import type { Severity } from "@/types/api";

interface SeverityBadgeProps {
  severity: Severity | string;
  className?: string;
}

export function SeverityBadge({ severity, className }: SeverityBadgeProps) {
  const { language } = useI18n();
  const key = (severity in SEVERITY_LABELS ? severity : "info") as Severity;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium",
        SEVERITY_STYLES[key],
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", SEVERITY_DOT_COLORS[key])} />
      {getSeverityLabel(key, language)}
    </span>
  );
}
