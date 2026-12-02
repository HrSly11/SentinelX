import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  CheckCircle2,
  Cpu,
  ExternalLink,
  PlugZap,
  RefreshCw,
  Save,
  Settings2,
  Sparkles,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";
import { getAiStatus, listAiAnalyses, testAiConnectivity } from "@/api/ai";
import { getChatbotStatus } from "@/api/chatbot";
import { listConfig, updateConfigKey } from "@/api/platform";
import { usePermission } from "@/auth/AuthContext";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/States";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Input";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Skeleton,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/Surface";
import { Switch } from "@/components/ui/Switch";
import { useI18n } from "@/i18n/I18nContext";
import { getErrorMessage } from "@/lib/errors";
import { formatDateTime, formatDurationMs } from "@/lib/format";
import { getAiAnalysisStatusLabel, getAiProviderLabel } from "@/lib/labels";
import { openStreamlitAiEngine } from "@/lib/streamlit";
import type { AiTestResult } from "@/types/api";

export function AiPage() {
  const { language, t } = useI18n();
  const canWriteAi = usePermission("ai:write");
  const canReadConfig = usePermission("config:read");
  const canWriteConfig = usePermission("config:write");
  const queryClient = useQueryClient();

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);
  const [corrFilter, setCorrFilter] = useState("");

  const [testPrompt, setTestPrompt] = useState("");
  const [testResult, setTestResult] = useState<AiTestResult | null>(null);

  // Quick AI config state
  const [aiEnabled, setAiEnabled] = useState(true);
  const [aiModel, setAiModel] = useState("qwen:0.5b");
  const [aiTemperature, setAiTemperature] = useState("0.1");
  const [aiTimeout, setAiTimeout] = useState("120");
  const [aiMaxEvents, setAiMaxEvents] = useState("40");

  const statusQuery = useQuery({
    queryKey: ["ai", "status"],
    queryFn: getAiStatus,
  });

  const chatbotStatusQuery = useQuery({
    queryKey: ["ai", "chatbot", "status"],
    queryFn: getChatbotStatus,
    retry: false,
  });

  const configQuery = useQuery({
    queryKey: ["config"],
    queryFn: listConfig,
    enabled: canReadConfig,
  });

  useEffect(() => {
    if (!configQuery.data) return;
    const byKey = new Map(configQuery.data.map((item) => [item.key, item.value]));
    if (byKey.has("ai.enabled")) setAiEnabled(Boolean(byKey.get("ai.enabled")));
    if (byKey.has("ai.model")) setAiModel(String(byKey.get("ai.model") ?? "qwen:0.5b"));
    if (byKey.has("ai.temperature")) setAiTemperature(String(byKey.get("ai.temperature") ?? "0.1"));
    if (byKey.has("ai.timeout_seconds"))
      setAiTimeout(String(byKey.get("ai.timeout_seconds") ?? "120"));
    if (byKey.has("ai.max_events_per_prompt"))
      setAiMaxEvents(String(byKey.get("ai.max_events_per_prompt") ?? "40"));
  }, [configQuery.data]);

  const analysesQuery = useQuery({
    queryKey: ["ai", "analyses", { page, pageSize, corrFilter }],
    queryFn: () =>
      listAiAnalyses({
        page,
        page_size: pageSize,
        correlation_id: corrFilter ? Number(corrFilter) : undefined,
      }),
  });

  const testMutation = useMutation({
    mutationFn: () => testAiConnectivity(testPrompt),
    onSuccess: (res) => {
      setTestResult(res);
      if (res.ok) {
        toast.success(
          language === "en"
            ? `Connectivity verified with ${res.model} in ${res.duration_ms} ms.`
            : `Conectividad verificada con ${res.model} en ${res.duration_ms} ms.`
        );
      } else {
        toast.warning(
          language === "en"
            ? `Test finished with warning: ${res.response}`
            : `Prueba finalizada con advertencia: ${res.response}`
        );
      }
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  const saveAiConfigMutation = useMutation({
    mutationFn: async () => {
      await updateConfigKey("ai.enabled", aiEnabled);
      await updateConfigKey("ai.model", aiModel.trim());
      await updateConfigKey("ai.temperature", Number(aiTemperature));
      await updateConfigKey("ai.timeout_seconds", Math.round(Number(aiTimeout)));
      await updateConfigKey("ai.max_events_per_prompt", Math.round(Number(aiMaxEvents)));
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      void queryClient.invalidateQueries({ queryKey: ["ai", "status"] });
      toast.success(t("ai.configSavedToast"));
    },
    onError: (err) => toast.error(getErrorMessage(err)),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("ai.title")}
        description={t("ai.description")}
        actions={
          <>
            <Button
              size="sm"
              onClick={() => openStreamlitAiEngine(language, "ui", "ai_page_header")}
            >
              <Sparkles className="h-3.5 w-3.5" />
              {t("ai.openStreamlit")}
              <ExternalLink className="h-3.5 w-3.5" />
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                void statusQuery.refetch();
                void chatbotStatusQuery.refetch();
              }}
              isLoading={statusQuery.isFetching}
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {t("ai.refreshStatus")}
            </Button>
          </>
        }
      />

      {/* Streamlit AI Engine + Cloud Multi-LLM Chatbot Status Banner */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="border-indigo-200 bg-gradient-to-br from-indigo-50 via-white to-cyan-50 dark:border-indigo-500/30 dark:from-indigo-950/40 dark:via-slate-900 dark:to-cyan-950/30 lg:col-span-2">
          <CardContent className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center">
            <div className="space-y-1.5">
              <div className="flex items-center gap-2 text-indigo-700 dark:text-indigo-300">
                <Sparkles className="h-4 w-4" />
                <span className="text-xs font-semibold uppercase tracking-wider">
                  SentinelX AI Lab
                </span>
              </div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                {t("ai.streamlitBannerTitle")}
              </h2>
              <p className="max-w-xl text-xs text-slate-600 dark:text-slate-400">
                {t("ai.streamlitBannerDesc")}
              </p>
            </div>
            <Button
              className="shrink-0"
              onClick={() => openStreamlitAiEngine(language, "ui", "ai_page_banner")}
            >
              <Sparkles className="h-4 w-4" />
              {t("ai.openStreamlit")}
              <ExternalLink className="h-3.5 w-3.5" />
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2">
              <Bot className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
              {t("ai.chatbotProviderTitle")}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {chatbotStatusQuery.isLoading ? (
              <Skeleton className="h-24 w-full" />
            ) : chatbotStatusQuery.data ? (
              <>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.chatbotActiveProvider")}
                  </span>
                  <Badge className="font-mono uppercase">
                    {chatbotStatusQuery.data.active_provider}
                  </Badge>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.chatbotActiveModel")}
                  </span>
                  <span className="font-mono font-semibold text-cyan-700 dark:text-cyan-300">
                    {chatbotStatusQuery.data.active_model}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">OpenAI / Gemini:</span>
                  <div className="flex gap-1.5">
                    <Badge
                      className={
                        chatbotStatusQuery.data.openai_configured
                          ? "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                          : ""
                      }
                    >
                      OpenAI:{" "}
                      {chatbotStatusQuery.data.openai_configured
                        ? t("ai.chatbotConfigured")
                        : t("ai.chatbotNotConfigured")}
                    </Badge>
                    <Badge
                      className={
                        chatbotStatusQuery.data.gemini_configured
                          ? "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                          : ""
                      }
                    >
                      Gemini:{" "}
                      {chatbotStatusQuery.data.gemini_configured
                        ? t("ai.chatbotConfigured")
                        : t("ai.chatbotNotConfigured")}
                    </Badge>
                  </div>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.chatbotMaxTokens")}
                  </span>
                  <span className="font-mono text-slate-700 dark:text-slate-300">
                    {chatbotStatusQuery.data.max_tokens}
                  </span>
                </div>
              </>
            ) : (
              <p className="text-slate-500 dark:text-slate-400">{t("ai.notConfigured")}</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Status + Connectivity Test + Quick Config */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Status Card */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Bot className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
              {t("ai.ollamaStatusTitle")}
            </CardTitle>
            <CardDescription>{t("ai.ollamaStatusDesc")}</CardDescription>
          </CardHeader>
          <CardContent>
            {statusQuery.isLoading ? (
              <Skeleton className="h-44 w-full" />
            ) : statusQuery.isError || !statusQuery.data ? (
              <ErrorState error={statusQuery.error} onRetry={() => void statusQuery.refetch()} />
            ) : (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.serviceEnabled")}
                  </span>
                  <Badge
                    className={
                      statusQuery.data.enabled
                        ? "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/60 dark:text-emerald-300"
                        : ""
                    }
                  >
                    {statusQuery.data.enabled ? t("common.active") : t("common.disabled")}
                  </Badge>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.ollamaReachability")}
                  </span>
                  <span className="flex items-center gap-1.5 font-medium">
                    {statusQuery.data.reachable ? (
                      <>
                        <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                        <span className="text-emerald-700 dark:text-emerald-300">
                          {t("ai.reachable")}
                        </span>
                      </>
                    ) : (
                      <>
                        <XCircle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                        <span className="text-amber-700 dark:text-amber-300">
                          {t("ai.unreachableFallback")}
                        </span>
                      </>
                    )}
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.baseEndpoint")}
                  </span>
                  <span className="font-mono text-slate-800 dark:text-slate-200">
                    {statusQuery.data.base_url}
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.configuredModel")}
                  </span>
                  <span className="font-mono font-semibold text-cyan-700 dark:text-cyan-300">
                    {statusQuery.data.model}
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.langchainVersion")}
                  </span>
                  <span className="font-mono text-slate-700 dark:text-slate-300">
                    {statusQuery.data.langchain_version}
                  </span>
                </div>

                <div>
                  <span className="text-slate-500 dark:text-slate-400">
                    {t("ai.detectedModels")}
                  </span>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {statusQuery.data.available_models.length === 0 ? (
                      <span className="text-slate-500">{t("ai.noneReported")}</span>
                    ) : (
                      statusQuery.data.available_models.map((m) => (
                        <Badge key={m} className="font-mono text-[10px]">
                          {m}
                        </Badge>
                      ))
                    )}
                  </div>
                </div>

                <div className="border-t border-slate-200 pt-2.5 dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 dark:text-slate-400">
                      {t("ai.optionalLangflow")}
                    </span>
                    <Badge>
                      {!statusQuery.data.langflow.configured
                        ? t("ai.notConfigured")
                        : statusQuery.data.langflow.reachable
                          ? t("ai.operational")
                          : t("ai.unreachable")}
                    </Badge>
                  </div>
                  {statusQuery.data.langflow.url && (
                    <p className="mt-1 truncate font-mono text-[11px] text-slate-500">
                      {statusQuery.data.langflow.url}
                    </p>
                  )}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Connectivity Test */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <PlugZap className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
              {t("ai.testTitle")}
            </CardTitle>
            <CardDescription>{t("ai.testDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="ai-prompt">{t("ai.testPromptLabel")}</Label>
              <Input
                id="ai-prompt"
                disabled={!canWriteAi}
                placeholder={t("ai.testPromptPlaceholder")}
                value={testPrompt}
                onChange={(e) => setTestPrompt(e.target.value)}
              />
            </div>

            {canWriteAi ? (
              <Button
                variant="secondary"
                className="w-full"
                onClick={() => testMutation.mutate()}
                isLoading={testMutation.isPending}
              >
                <PlugZap className="h-4 w-4" />
                {t("ai.testButton")}
              </Button>
            ) : (
              <p className="text-xs text-slate-500">{t("ai.testPermissionHint")}</p>
            )}

            {testResult && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5 dark:border-slate-800 dark:bg-slate-950">
                <div className="flex items-center justify-between">
                  <span
                    className={
                      testResult.ok
                        ? "font-semibold text-emerald-700 dark:text-emerald-300"
                        : "font-semibold text-amber-700 dark:text-amber-300"
                    }
                  >
                    {testResult.ok ? t("ai.testValid") : t("ai.testFallback")}
                  </span>
                  <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                    {testResult.model} · {formatDurationMs(testResult.duration_ms)}
                  </span>
                </div>
                <p className="font-mono text-[11px] text-slate-700 whitespace-pre-wrap dark:text-slate-300">
                  {testResult.response}
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Quick AI Configuration Editor */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Settings2 className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
              {t("ai.configTitle")}
            </CardTitle>
            <CardDescription>{t("ai.configDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {!canReadConfig ? (
              <p className="text-xs text-slate-500 dark:text-slate-400">{t("ai.configNoAccess")}</p>
            ) : (
              <>
                <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-800 dark:bg-slate-950/60">
                  <Label htmlFor="cfg-ai-enabled">{t("ai.configEnableLlm")}</Label>
                  <Switch
                    id="cfg-ai-enabled"
                    checked={aiEnabled}
                    disabled={!canWriteConfig}
                    onCheckedChange={setAiEnabled}
                  />
                </div>

                <div className="space-y-1">
                  <Label htmlFor="cfg-ai-model">{t("ai.configModel")}</Label>
                  <Input
                    id="cfg-ai-model"
                    list="ollama-models-list"
                    disabled={!canWriteConfig}
                    className="font-mono text-xs"
                    value={aiModel}
                    onChange={(e) => setAiModel(e.target.value)}
                  />
                  <datalist id="ollama-models-list">
                    {statusQuery.data?.available_models.map((m) => (
                      <option key={m} value={m} />
                    ))}
                  </datalist>
                </div>

                <div className="grid grid-cols-3 gap-2">
                  <div className="space-y-1">
                    <Label htmlFor="cfg-ai-temp">{t("ai.configTemp")}</Label>
                    <Input
                      id="cfg-ai-temp"
                      type="number"
                      step="0.05"
                      min="0"
                      max="2"
                      disabled={!canWriteConfig}
                      value={aiTemperature}
                      onChange={(e) => setAiTemperature(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="cfg-ai-timeout">{t("ai.configTimeout")}</Label>
                    <Input
                      id="cfg-ai-timeout"
                      type="number"
                      min="5"
                      max="900"
                      disabled={!canWriteConfig}
                      value={aiTimeout}
                      onChange={(e) => setAiTimeout(e.target.value)}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="cfg-ai-maxev">{t("ai.configMaxEvents")}</Label>
                    <Input
                      id="cfg-ai-maxev"
                      type="number"
                      min="1"
                      max="200"
                      disabled={!canWriteConfig}
                      value={aiMaxEvents}
                      onChange={(e) => setAiMaxEvents(e.target.value)}
                    />
                  </div>
                </div>

                {canWriteConfig && (
                  <Button
                    className="w-full"
                    onClick={() => saveAiConfigMutation.mutate()}
                    isLoading={saveAiConfigMutation.isPending}
                  >
                    <Save className="h-4 w-4" />
                    {t("ai.configSave")}
                  </Button>
                )}
              </>
            )}
          </CardContent>
        </Card>
      </div>

      {/* LangChain & LangFlow 7-Stage Security Pipeline Topology */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-cyan-600 dark:text-cyan-400" />
            {t("ai.topologyTitle")}
          </CardTitle>
          <CardDescription>{t("ai.topologyDesc")}</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-7">
            {[
              {
                step: "1. ChatInput",
                title: language === "en" ? "Correlated Events" : "Eventos Correlacionados",
                desc:
                  language === "en"
                    ? "Receives the multi-source cluster (VPN, EDR, FW, AD) and matched rule."
                    : "Recibe el clúster multi-fuente (VPN, EDR, FW, AD) y la regla activada.",
              },
              {
                step: "2. Sanitizer",
                title: "Anti-Prompt-Injection",
                desc:
                  language === "en"
                    ? "Neutralizes delimiters (<<<, >>>, EVENTS_JSON), control chars, and truncates fields."
                    : "Neutraliza delimitadores (<<<, >>>, EVENTS_JSON), caracteres de control y trunca campos.",
              },
              {
                step: "3. ContextBuilder",
                title: language === "en" ? "Closed valid_event_ids" : "Conjunto valid_event_ids",
                desc:
                  language === "en"
                    ? "Extracts the closed set of real event IDs allowed as verifiable evidence."
                    : "Extrae el conjunto cerrado de IDs reales permitidos para sustentar evidencia.",
              },
              {
                step: "4. Prompt",
                title: language === "en" ? "Delimited SOC Prompt" : "Plantilla Delimitada SOC",
                desc:
                  language === "en"
                    ? "Isolates untrusted telemetry between <<<EVENTS_JSON and EVENTS_JSON>>>."
                    : "Aísla datos no confiables entre <<<EVENTS_JSON y EVENTS_JSON>>>.",
              },
              {
                step: "5. OllamaModel",
                title: "ChatOllama Inference",
                desc:
                  language === "en"
                    ? "Executes local model in structured JSON mode with low temperature."
                    : "Ejecuta el modelo local en modo JSON estructurado con baja temperatura.",
              },
              {
                step: "6. Validator",
                title: language === "en" ? "Anti-Hallucination Guard" : "Filtro Anti-Alucinación",
                desc:
                  language === "en"
                    ? "Validates via Pydantic and drops any claim or technique citing unknown event_ids."
                    : "Valida con Pydantic y descarta cualquier hecho o técnica con event_ids inexistentes.",
              },
              {
                step: "7. ChatOutput",
                title: language === "en" ? "Deterministic Fallback" : "Salida / Fallback Determinista",
                desc:
                  language === "en"
                    ? "Switches to fallback.build() if the LLM fails or lacks verifiable evidence."
                    : "Conmuta a fallback.build() si el LLM falla o no deja hechos sustentados.",
              },
            ].map((node) => (
              <div
                key={node.step}
                className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1 dark:border-slate-800 dark:bg-slate-950/70"
              >
                <div className="font-mono text-[10px] font-semibold text-cyan-700 dark:text-cyan-400">
                  {node.step}
                </div>
                <div className="font-medium text-slate-900 dark:text-slate-100">{node.title}</div>
                <p className="text-[11px] leading-relaxed text-slate-600 dark:text-slate-400">
                  {node.desc}
                </p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Paginated AI Analyses History */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>{t("ai.historyTitle")}</CardTitle>
            <CardDescription>{t("ai.historyDesc")}</CardDescription>
          </div>
          <div className="w-56">
            <Input
              placeholder={t("ai.filterCorrelation")}
              type="number"
              min={1}
              value={corrFilter}
              onChange={(e) => {
                setCorrFilter(e.target.value);
                setPage(1);
              }}
            />
          </div>
        </CardHeader>
        <CardContent className="p-0">
          {analysesQuery.isLoading ? (
            <TableSkeleton rows={5} />
          ) : analysesQuery.isError ? (
            <div className="p-4">
              <ErrorState
                error={analysesQuery.error}
                onRetry={() => void analysesQuery.refetch()}
              />
            </div>
          ) : (analysesQuery.data?.items ?? []).length === 0 ? (
            <EmptyState
              icon={<Cpu className="h-5 w-5" />}
              title={t("ai.emptyHistory")}
              description={t("ai.emptyHistoryDesc")}
            />
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("ai.col.idDate")}</TableHead>
                    <TableHead>{t("ai.col.correlation")}</TableHead>
                    <TableHead>{t("ai.col.providerModel")}</TableHead>
                    <TableHead>{t("ai.col.status")}</TableHead>
                    <TableHead>{t("ai.col.aiRisk")}</TableHead>
                    <TableHead>{t("ai.col.narrative")}</TableHead>
                    <TableHead>{t("ai.col.duration")}</TableHead>
                    <TableHead className="text-right">{t("ai.col.inspect")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {analysesQuery.data?.items.map((item) => (
                    <TableRow key={item.id}>
                      <TableCell>
                        <div className="font-mono text-xs text-slate-900 dark:text-slate-200">
                          AI-{item.id}
                        </div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400">
                          {formatDateTime(item.created_at)}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Link
                          to={`/correlations/${item.correlation_id}`}
                          className="font-mono text-xs font-semibold text-cyan-700 hover:underline dark:text-cyan-300"
                        >
                          CORR-{item.correlation_id}
                        </Link>
                      </TableCell>
                      <TableCell>
                        <div className="text-xs text-slate-800 dark:text-slate-200">
                          {getAiProviderLabel(item.provider, language)}
                        </div>
                        <div className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                          {item.model}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge
                          className={
                            item.provider === "deterministic"
                              ? "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/50 dark:text-amber-300"
                              : "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/50 dark:text-emerald-300"
                          }
                        >
                          {getAiAnalysisStatusLabel(item.status, language)}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <SeverityBadge severity={item.risk_classification} />
                      </TableCell>
                      <TableCell className="max-w-sm truncate text-xs text-slate-700 dark:text-slate-300">
                        {item.narrative}
                      </TableCell>
                      <TableCell className="font-mono text-xs text-slate-500 dark:text-slate-400">
                        {formatDurationMs(item.duration_ms)}
                      </TableCell>
                      <TableCell className="text-right">
                        <Link
                          to={`/correlations/${item.correlation_id}`}
                          className="inline-flex items-center gap-1 text-xs font-medium text-cyan-700 hover:underline dark:text-cyan-400"
                        >
                          {t("ai.viewFull")}
                          <ExternalLink className="h-3 w-3" />
                        </Link>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <Pagination
                page={analysesQuery.data?.page ?? page}
                pageSize={analysesQuery.data?.page_size ?? pageSize}
                total={analysesQuery.data?.total ?? 0}
                pages={analysesQuery.data?.pages ?? 1}
                onPageChange={setPage}
                onPageSizeChange={(sz) => {
                  setPageSize(sz);
                  setPage(1);
                }}
              />
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
