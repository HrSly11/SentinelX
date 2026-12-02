import { Link } from "react-router-dom";
import {
  Bot,
  CheckCircle2,
  Cpu,
  Eye,
  Lightbulb,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { Button } from "@/components/ui/Button";
import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Surface";
import { useI18n } from "@/i18n/I18nContext";
import { cn } from "@/lib/cn";
import { formatDateTime, formatDurationMs } from "@/lib/format";
import {
  CONFIDENCE_STYLES,
  getAiAnalysisStatusLabel,
  getAiProviderLabel,
  getConfidenceLabel,
} from "@/lib/labels";
import type { AiAnalysis } from "@/types/api";

interface AiAnalysisPanelProps {
  analysis: AiAnalysis | null;
  canReanalyze?: boolean;
  isReanalyzing?: boolean;
  onReanalyze?: () => void;
  onSelectEventId?: (eventId: number) => void;
}

export function AiAnalysisPanel({
  analysis,
  canReanalyze = false,
  isReanalyzing = false,
  onReanalyze,
  onSelectEventId,
}: AiAnalysisPanelProps) {
  const { t, language } = useI18n();

  const renderEventPill = (eventId: number) => {
    const pillClass =
      "inline-flex items-center rounded border border-cyan-200 bg-cyan-50 px-1.5 py-0.5 font-mono text-[11px] font-medium text-cyan-800 transition hover:bg-cyan-100 dark:border-cyan-800/70 dark:bg-cyan-950/60 dark:text-cyan-300 dark:hover:bg-cyan-900/70";
    if (onSelectEventId) {
      return (
        <button
          key={eventId}
          type="button"
          onClick={() => onSelectEventId(eventId)}
          className={pillClass}
        >
          EVT-{eventId}
        </button>
      );
    }
    return (
      <Link key={eventId} to={`/events/${eventId}`} className={pillClass}>
        EVT-{eventId}
      </Link>
    );
  };

  return (
    <Card className="border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900/85">
      <CardHeader className="flex flex-col gap-3 border-b border-slate-200 pb-4 dark:border-slate-800/80 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Bot className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
            <CardTitle>{t("aiPanel.title")}</CardTitle>
            {analysis && (
              <>
                <Badge className="font-mono text-[11px]">
                  {getAiProviderLabel(analysis.provider, language)}
                </Badge>
                <SeverityBadge severity={analysis.risk_classification} />
              </>
            )}
          </div>
          {analysis && (
            <p className="text-xs text-slate-600 dark:text-slate-400">
              {t("aiPanel.model")}{" "}
              <span className="font-mono text-slate-800 dark:text-slate-300">
                {analysis.model}
              </span>{" "}
              · {t("aiPanel.status")}{" "}
              <span className="text-slate-800 dark:text-slate-300">
                {getAiAnalysisStatusLabel(analysis.status, language)}
              </span>{" "}
              · {t("aiPanel.duration")}{" "}
              <span className="font-mono">{formatDurationMs(analysis.duration_ms)}</span> ·{" "}
              {formatDateTime(analysis.created_at)}
            </p>
          )}
        </div>

        {canReanalyze && onReanalyze && (
          <Button variant="outline" size="sm" isLoading={isReanalyzing} onClick={onReanalyze}>
            <RefreshCw className="h-3.5 w-3.5" />
            {t("aiPanel.reanalyze")}
          </Button>
        )}
      </CardHeader>

      <CardContent className="space-y-5 pt-5">
        {!analysis ? (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-400">
            {t("aiPanel.empty")}
            {canReanalyze && onReanalyze && (
              <div className="mt-3">
                <Button size="sm" isLoading={isReanalyzing} onClick={onReanalyze}>
                  <Sparkles className="h-3.5 w-3.5" />
                  {t("aiPanel.runNow")}
                </Button>
              </div>
            )}
          </div>
        ) : (
          <>
            {analysis.provider === "deterministic" && (
              <div
                role="status"
                className="flex items-start gap-3 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-200"
              >
                <Cpu className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                <div>
                  <p className="font-semibold text-amber-900 dark:text-amber-200">
                    {t("aiPanel.deterministicTitle")}
                  </p>
                  <p className="mt-0.5 text-amber-800 dark:text-amber-200/85">
                    {t("aiPanel.deterministicDesc")}
                  </p>
                </div>
              </div>
            )}

            {/* Explanatory narrative */}
            <section className="space-y-2">
              <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-cyan-700 dark:text-cyan-300">
                <Sparkles className="h-3.5 w-3.5" />
                {t("aiPanel.narrative")}
              </h4>
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-800 whitespace-pre-line dark:border-slate-800 dark:bg-slate-950/70 dark:text-slate-200">
                {analysis.narrative || t("aiPanel.noNarrative")}
              </div>
            </section>

            <div className="grid gap-4 lg:grid-cols-2">
              {/* Observed facts */}
              <section className="space-y-2">
                <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
                  <Eye className="h-3.5 w-3.5" />
                  {t("aiPanel.observedFacts", { count: analysis.observed_facts.length })}
                </h4>
                {analysis.observed_facts.length === 0 ? (
                  <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
                    {t("aiPanel.noFacts")}
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {analysis.observed_facts.map((fact, idx) => (
                      <li
                        key={idx}
                        className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-200"
                      >
                        <p>{fact.statement}</p>
                        {fact.event_ids.length > 0 && (
                          <div className="mt-2 flex flex-wrap items-center gap-1.5">
                            <span className="text-[11px] text-slate-500 dark:text-slate-400">
                              {t("aiPanel.evidence")}
                            </span>
                            {fact.event_ids.map((eid) => renderEventPill(eid))}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {/* Inferences */}
              <section className="space-y-2">
                <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-700 dark:text-amber-300">
                  <Lightbulb className="h-3.5 w-3.5" />
                  {t("aiPanel.inferences", { count: analysis.inferences.length })}
                </h4>
                {analysis.inferences.length === 0 ? (
                  <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
                    {t("aiPanel.noInferences")}
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {analysis.inferences.map((inf, idx) => (
                      <li
                        key={idx}
                        className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-200"
                      >
                        <div className="mb-1.5 flex items-center justify-between gap-2">
                          <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                            {t("aiPanel.hypothesis", { num: idx + 1 })}
                          </span>
                          <span
                            className={cn(
                              "inline-flex items-center rounded border px-1.5 py-0.5 text-[11px] font-medium",
                              CONFIDENCE_STYLES[inf.confidence] ?? CONFIDENCE_STYLES.medium
                            )}
                          >
                            {getConfidenceLabel(inf.confidence, language)}
                          </span>
                        </div>
                        <p>{inf.statement}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              {/* MITRE ATT&CK patterns */}
              <section className="space-y-2">
                <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-orange-700 dark:text-orange-300">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  {t("aiPanel.mitre", { count: analysis.attack_patterns.length })}
                </h4>
                {analysis.attack_patterns.length === 0 ? (
                  <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
                    {t("aiPanel.noMitre")}
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {analysis.attack_patterns.map((pat, idx) => (
                      <li
                        key={idx}
                        className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-200"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded border border-orange-200 bg-orange-50 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-orange-700 dark:border-orange-800/70 dark:bg-orange-950/60 dark:text-orange-300">
                            {pat.technique_id}
                          </span>
                          <span className="font-medium text-slate-900 dark:text-slate-100">
                            {pat.name}
                          </span>
                        </div>
                        {pat.evidence_event_ids.length > 0 && (
                          <div className="mt-2 flex flex-wrap items-center gap-1.5">
                            <span className="text-[11px] text-slate-500 dark:text-slate-400">
                              {t("aiPanel.events")}
                            </span>
                            {pat.evidence_event_ids.map((eid) => renderEventPill(eid))}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {/* Response recommendations */}
              <section className="space-y-2">
                <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-700 dark:text-sky-300">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {t("aiPanel.recommendations", { count: analysis.recommendations.length })}
                </h4>
                {analysis.recommendations.length === 0 ? (
                  <p className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
                    {t("aiPanel.noRecommendations")}
                  </p>
                ) : (
                  <ol className="space-y-2">
                    {analysis.recommendations.map((rec, idx) => (
                      <li
                        key={idx}
                        className="flex items-start gap-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950/60 dark:text-slate-200"
                      >
                        <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-sky-200 bg-sky-50 font-mono text-[11px] font-semibold text-sky-700 dark:border-sky-800/70 dark:bg-sky-950/70 dark:text-sky-300">
                          {idx + 1}
                        </span>
                        <span>{rec}</span>
                      </li>
                    ))}
                  </ol>
                )}
              </section>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
