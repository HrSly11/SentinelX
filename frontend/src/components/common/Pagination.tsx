import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { useI18n } from "@/i18n/I18nContext";
import { formatNumber } from "@/lib/format";

interface PaginationProps {
  page: number;
  pageSize: number;
  total: number;
  pages: number;
  onPageChange: (nextPage: number) => void;
  onPageSizeChange?: (nextPageSize: number) => void;
}

export function Pagination({
  page,
  pageSize,
  total,
  pages,
  onPageChange,
  onPageSizeChange,
}: PaginationProps) {
  const { t } = useI18n();
  const safePages = Math.max(1, pages || Math.ceil(total / pageSize) || 1);
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);

  return (
    <div className="flex flex-col gap-3 border-t border-slate-200 px-4 py-3 dark:border-slate-800/80 sm:flex-row sm:items-center sm:justify-between">
      <div className="text-xs text-slate-600 dark:text-slate-400">
        {t("common.showing")}{" "}
        <span className="font-mono font-medium text-slate-900 dark:text-slate-200">
          {formatNumber(start)}
        </span>
        –
        <span className="font-mono font-medium text-slate-900 dark:text-slate-200">
          {formatNumber(end)}
        </span>{" "}
        {t("common.of")}{" "}
        <span className="font-mono font-medium text-slate-900 dark:text-slate-200">
          {formatNumber(total)}
        </span>{" "}
        {t("common.records")}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        {onPageSizeChange && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-600 dark:text-slate-400">{t("common.rows")}</span>
            <Select
              aria-label={t("common.pageSize")}
              className="h-8 w-20 text-xs"
              value={String(pageSize)}
              onChange={(e) => onPageSizeChange(Number(e.target.value))}
            >
              {[10, 20, 50, 100].map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </Select>
          </div>
        )}

        <div className="flex items-center gap-1.5">
          <Button
            variant="outline"
            size="sm"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            aria-label={t("common.prevPage")}
          >
            <ChevronLeft className="h-4 w-4" />
            {t("common.previous")}
          </Button>
          <span className="px-2 font-mono text-xs text-slate-700 dark:text-slate-300">
            {page} / {safePages}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={page >= safePages}
            onClick={() => onPageChange(page + 1)}
            aria-label={t("common.nextPage")}
          >
            {t("common.next")}
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
