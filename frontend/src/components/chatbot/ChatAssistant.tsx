import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Bot,
  Check,
  Loader2,
  Mic,
  MicOff,
  Send,
  Sparkles,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { recordClientAuditEvent } from "@/api/audit";
import { getChatbotStatus, sendChatMessage } from "@/api/chatbot";
import { useTheme } from "@/context/ThemeContext";
import { translate, useI18n } from "@/i18n/I18nContext";
import { cn } from "@/lib/cn";
import { openStreamlitAiEngine } from "@/lib/streamlit";
import type { ChatAction, ChatHistoryItem, Language, ThemeMode } from "@/types/api";

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  length: number;
  [index: number]: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: {
    length: number;
    [index: number]: SpeechRecognitionResultLike;
  };
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  inputMode?: "text" | "voice";
  provider?: string;
  model?: string;
  actions?: ChatAction[];
}

function formatTimeNow(lang: Language): string {
  try {
    return new Date().toLocaleTimeString(lang === "en" ? "en-US" : "es-ES", {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

function formatProviderBadge(
  provider: string | undefined,
  model: string | undefined,
  fallbackText: string
): string {
  if (!provider || provider === "fallback" || provider === "deterministic" || provider === "local") {
    return model ? `${fallbackText} · ${model}` : fallbackText;
  }
  const label =
    provider === "openai"
      ? "OpenAI"
      : provider === "gemini"
        ? "Gemini"
        : provider === "ollama"
          ? "Ollama"
          : provider;
  return model ? `${label} · ${model}` : label;
}

function formatActionChip(action: ChatAction, lang: Language): string {
  if (action.label && action.label.trim()) {
    return action.label.trim();
  }
  if (action.type === "set_theme") {
    return action.value === "light"
      ? translate(lang, "chatbot.action.themeLight")
      : translate(lang, "chatbot.action.themeDark");
  }
  if (action.type === "set_language") {
    return action.value === "en"
      ? translate(lang, "chatbot.action.langEn")
      : translate(lang, "chatbot.action.langEs");
  }
  if (action.type === "navigate") {
    return translate(lang, "chatbot.action.navigate", { route: action.value });
  }
  return translate(lang, "chatbot.action.openAiEngine");
}

export function ChatAssistant() {
  const { theme, setTheme } = useTheme();
  const { language, setLanguage, t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();

  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
  const [interimTranscript, setInterimTranscript] = useState("");
  const [ttsEnabled, setTtsEnabled] = useState(false);
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const speechSupported = useMemo(() => Boolean(getSpeechRecognitionCtor()), []);

  const statusQuery = useQuery({
    queryKey: ["ai", "chatbot", "status"],
    queryFn: getChatbotStatus,
    staleTime: 60_000,
    retry: false,
  });

  useEffect(() => {
    if (open && messagesEndRef.current && typeof messagesEndRef.current.scrollIntoView === "function") {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, open, interimTranscript]);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort();
        } catch {
          // Ignore cleanup errors
        }
        recognitionRef.current = null;
      }
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        try {
          window.speechSynthesis.cancel();
        } catch {
          // Ignore synthesis cleanup errors
        }
      }
    };
  }, []);

  const speakReply = useCallback((text: string, targetLang: Language) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = targetLang === "en" ? "en-US" : "es-ES";
      utterance.rate = 1.02;
      window.speechSynthesis.speak(utterance);
    } catch {
      // Ignore browser TTS restriction errors
    }
  }, []);

  const handleSend = useCallback(
    async (rawText: string, inputMode: "text" | "voice" = "text") => {
      const trimmed = rawText.trim();
      if (!trimmed || sending) return;

      const userMsg: ChatMessageItem = {
        id: `u-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        role: "user",
        content: trimmed,
        timestamp: formatTimeNow(language),
        inputMode,
      };

      const historyPayload: ChatHistoryItem[] = messages.slice(-10).map((m) => ({
        role: m.role,
        content: m.content,
      }));

      setMessages((prev) => [...prev, userMsg]);
      setInput("");
      setInterimTranscript("");
      setSending(true);

      try {
        const response = await sendChatMessage({
          message: trimmed,
          input_mode: inputMode,
          ui_state: {
            theme,
            language,
            route: location.pathname,
          },
          history: historyPayload,
        });

        let effectiveLang: Language = language;
        const executedActions = response.actions ?? [];

        // Dispatch every returned UI action
        for (const action of executedActions) {
          if (action.type === "set_language" && (action.value === "es" || action.value === "en")) {
            effectiveLang = action.value;
            setLanguage(action.value, "chatbot");
          }
        }

        for (const action of executedActions) {
          if (action.type === "set_theme" && (action.value === "light" || action.value === "dark")) {
            setTheme(action.value as ThemeMode, "chatbot");
          } else if (action.type === "navigate" && action.value) {
            navigate(action.value);
          } else if (action.type === "open_ai_engine") {
            if (action.value === "/ai") {
              navigate("/ai");
              void recordClientAuditEvent({
                action: "ai_engine_open",
                module: "chatbot",
                details: { route: "/ai", language: effectiveLang, trigger: "chatbot_action" },
              });
            } else {
              openStreamlitAiEngine(effectiveLang, "chatbot", "chatbot_action");
            }
          }
        }

        const assistantMsg: ChatMessageItem = {
          id: `a-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          role: "assistant",
          content: response.reply,
          timestamp: formatTimeNow(effectiveLang),
          provider: response.provider,
          model: response.model,
          actions: executedActions,
        };

        setMessages((prev) => [...prev, assistantMsg]);

        if (executedActions.length > 0) {
          const summary = executedActions
            .map((a) => formatActionChip(a, effectiveLang))
            .join(" · ");
          toast.success(translate(effectiveLang, "chatbot.actionExecutedToast", { summary }));
        }

        if (ttsEnabled && response.reply) {
          speakReply(response.reply, effectiveLang);
        }
      } catch {
        const errorMsg: ChatMessageItem = {
          id: `e-${Date.now()}`,
          role: "assistant",
          content: t("chatbot.errorReply"),
          timestamp: formatTimeNow(language),
        };
        setMessages((prev) => [...prev, errorMsg]);
      } finally {
        setSending(false);
      }
    },
    [
      sending,
      language,
      messages,
      theme,
      location.pathname,
      setLanguage,
      setTheme,
      navigate,
      ttsEnabled,
      speakReply,
      t,
    ]
  );

  const toggleVoiceListening = useCallback(() => {
    const SpeechCtor = getSpeechRecognitionCtor();
    if (!SpeechCtor) {
      toast.info(t("chatbot.voiceUnsupported"));
      return;
    }

    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      setInterimTranscript("");
      void recordClientAuditEvent({
        action: "chatbot_voice_toggle",
        module: "chatbot",
        details: { enabled: false, language },
      });
      return;
    }

    try {
      const recognition = new SpeechCtor();
      recognition.lang = language === "en" ? "en-US" : "es-ES";
      recognition.continuous = false;
      recognition.interimResults = true;

      let finalCaptured = "";

      recognition.onresult = (event) => {
        let interim = "";
        let finalized = "";
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const result = event.results[i];
          const text = result?.[0]?.transcript ?? "";
          if (result.isFinal) {
            finalized += text;
          } else {
            interim += text;
          }
        }
        if (finalized) {
          finalCaptured = `${finalCaptured} ${finalized}`.trim();
          setInterimTranscript(finalCaptured);
        } else {
          setInterimTranscript(interim);
        }
      };

      recognition.onerror = () => {
        setListening(false);
        setInterimTranscript("");
      };

      recognition.onend = () => {
        setListening(false);
        recognitionRef.current = null;
        if (finalCaptured.trim()) {
          void handleSend(finalCaptured.trim(), "voice");
        } else {
          setInterimTranscript("");
        }
      };

      recognitionRef.current = recognition;
      setListening(true);
      setInterimTranscript("");
      recognition.start();

      void recordClientAuditEvent({
        action: "chatbot_voice_toggle",
        module: "chatbot",
        details: { enabled: true, language },
      });
    } catch {
      setListening(false);
      setInterimTranscript("");
    }
  }, [listening, language, handleSend, t]);

  const modelBadgeText = formatProviderBadge(
    statusQuery.data?.active_provider,
    statusQuery.data?.active_model,
    t("chatbot.fallbackModel")
  );

  const quickChips = useMemo(
    () => [
      t("chatbot.quick.dark"),
      t("chatbot.quick.light"),
      t("chatbot.quick.switchLang"),
      t("chatbot.quick.audit"),
      t("chatbot.quick.summary"),
    ],
    [t]
  );

  return (
    <div className="fixed bottom-5 right-5 z-40 flex flex-col items-end">
      {open && (
        <section
          aria-label={t("chatbot.title")}
          className="mb-3 flex h-[540px] max-h-[80vh] w-[370px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white text-slate-900 shadow-2xl dark:border-slate-700/90 dark:bg-slate-900 dark:text-slate-100"
        >
          {/* Header */}
          <div className="flex items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/90">
            <div className="flex min-w-0 items-center gap-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-cyan-500/40 bg-cyan-50 text-cyan-700 dark:bg-cyan-950/70 dark:text-cyan-400">
                <Bot className="h-5 w-5" />
              </div>
              <div className="min-w-0">
                <h3 className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                  {t("chatbot.title")}
                </h3>
                <div className="mt-0.5 flex items-center gap-1.5">
                  <span className="inline-block h-1.5 w-1.5 rounded-full bg-emerald-500" />
                  <span className="truncate font-mono text-[10px] text-slate-600 dark:text-slate-400">
                    {modelBadgeText}
                  </span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setTtsEnabled((prev) => !prev)}
                title={ttsEnabled ? t("chatbot.ttsOn") : t("chatbot.ttsOff")}
                aria-label={ttsEnabled ? t("chatbot.ttsOn") : t("chatbot.ttsOff")}
                className={cn(
                  "rounded-lg p-1.5 transition",
                  ttsEnabled
                    ? "bg-cyan-100 text-cyan-700 dark:bg-cyan-950/70 dark:text-cyan-300"
                    : "text-slate-500 hover:bg-slate-200/70 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                )}
              >
                {ttsEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label={t("chatbot.closeLabel")}
                className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-200/70 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Quick command chips */}
          <div className="flex flex-wrap gap-1.5 border-b border-slate-200 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-950/50">
            {quickChips.map((chip) => (
              <button
                key={chip}
                type="button"
                disabled={sending}
                onClick={() => void handleSend(chip, "text")}
                className="rounded-full border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 transition hover:border-cyan-500 hover:bg-cyan-50 hover:text-cyan-800 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-cyan-500/60 dark:hover:bg-cyan-950/40 dark:hover:text-cyan-300"
              >
                {chip}
              </button>
            ))}
          </div>

          {/* Messages */}
          <div className="flex-1 space-y-3 overflow-y-auto px-3.5 py-3">
            {/* Welcome bubble */}
            <div className="flex items-start gap-2">
              <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-cyan-100 text-cyan-700 dark:bg-cyan-950 dark:text-cyan-300">
                <Sparkles className="h-3.5 w-3.5" />
              </div>
              <div className="max-w-[85%] rounded-2xl rounded-tl-sm border border-slate-200 bg-slate-50 px-3 py-2 text-xs leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-950/80 dark:text-slate-200">
                {t("chatbot.welcome")}
              </div>
            </div>

            {messages.map((msg) => {
              const isUser = msg.role === "user";
              return (
                <div
                  key={msg.id}
                  className={cn("flex flex-col", isUser ? "items-end" : "items-start")}
                >
                  <div
                    className={cn(
                      "max-w-[88%] rounded-2xl px-3 py-2 text-xs leading-relaxed",
                      isUser
                        ? "rounded-tr-sm bg-cyan-600 text-white dark:bg-cyan-500 dark:text-slate-950 font-medium"
                        : "rounded-tl-sm border border-slate-200 bg-slate-50 text-slate-800 dark:border-slate-800 dark:bg-slate-950/80 dark:text-slate-100"
                    )}
                  >
                    <p className="whitespace-pre-wrap">{msg.content}</p>

                    {!isUser && msg.actions && msg.actions.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {msg.actions.map((action, idx) => (
                          <span
                            key={`${msg.id}-act-${idx}`}
                            data-testid="chatbot-action-badge"
                            className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-800 dark:border-emerald-700/70 dark:bg-emerald-950/70 dark:text-emerald-300"
                          >
                            <Check className="h-3 w-3" />
                            {formatActionChip(action, language)}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="mt-1 flex items-center gap-1.5 px-1 text-[10px] text-slate-400">
                    {msg.inputMode === "voice" && <Mic className="h-2.5 w-2.5 text-cyan-500" />}
                    <span>{msg.timestamp}</span>
                    {!isUser && msg.model && (
                      <span className="font-mono opacity-80">· {msg.model}</span>
                    )}
                  </div>
                </div>
              );
            })}

            {sending && (
              <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-cyan-500" />
                <span>{t("chatbot.thinking")}</span>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Live voice interim preview */}
          {listening && (
            <div className="flex items-center gap-2 border-t border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700 dark:border-rose-800/70 dark:bg-rose-950/50 dark:text-rose-200">
              <span className="h-2 w-2 shrink-0 animate-ping rounded-full bg-rose-500" />
              <span className="truncate">
                {interimTranscript || t("chatbot.voiceListening")}
              </span>
            </div>
          )}

          {/* Input composer */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void handleSend(input, "text");
            }}
            className="border-t border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-950/90"
          >
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={toggleVoiceListening}
                title={
                  !speechSupported
                    ? t("chatbot.voiceUnsupported")
                    : listening
                      ? t("chatbot.voiceStop")
                      : t("chatbot.voiceStart")
                }
                aria-label={listening ? t("chatbot.voiceStop") : t("chatbot.voiceStart")}
                className={cn(
                  "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border transition",
                  listening
                    ? "animate-pulse border-rose-500 bg-rose-600 text-white"
                    : speechSupported
                      ? "border-slate-300 bg-white text-slate-700 hover:border-cyan-500 hover:text-cyan-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-cyan-500 dark:hover:text-cyan-300"
                      : "border-slate-200 bg-slate-100 text-slate-400 dark:border-slate-800 dark:bg-slate-900/50 dark:text-slate-500"
                )}
              >
                {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>

              <input
                type="text"
                value={input}
                disabled={sending}
                onChange={(e) => setInput(e.target.value)}
                placeholder={t("chatbot.placeholder")}
                aria-label={t("chatbot.placeholder")}
                className="h-9 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-cyan-600 focus:outline-none focus:ring-1 focus:ring-cyan-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:placeholder:text-slate-500 dark:focus:border-cyan-500 dark:focus:ring-cyan-500"
              />

              <button
                type="submit"
                disabled={sending || !input.trim()}
                aria-label={t("chatbot.send")}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-cyan-600 text-white transition hover:bg-cyan-500 disabled:opacity-40 dark:bg-cyan-500 dark:text-slate-950 dark:hover:bg-cyan-400"
              >
                <Send className="h-4 w-4" />
              </button>
            </div>
          </form>
        </section>
      )}

      {/* Floating Launcher Button */}
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={open ? t("chatbot.closeLabel") : t("chatbot.launcherLabel")}
        aria-expanded={open}
        className="group relative flex h-13 items-center gap-2 rounded-full border border-cyan-500/40 bg-cyan-600 px-4 py-3 text-xs font-semibold text-white shadow-xl shadow-cyan-950/30 transition hover:bg-cyan-500 focus:outline-none focus:ring-2 focus:ring-cyan-400 focus:ring-offset-2 dark:bg-cyan-500 dark:text-slate-950 dark:hover:bg-cyan-400 dark:focus:ring-offset-slate-950"
      >
        <span className="relative flex h-5 w-5 items-center justify-center">
          {open ? <X className="h-5 w-5" /> : <Bot className="h-5 w-5" />}
          {!open && (
            <span className="absolute -right-1 -top-1 flex h-2.5 w-2.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-300 opacity-75" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-400" />
            </span>
          )}
        </span>
        <span className="hidden sm:inline">{t("chatbot.title")}</span>
      </button>
    </div>
  );
}
