import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as chatbotApi from "@/api/chatbot";
import * as auditApi from "@/api/audit";
import * as usersApi from "@/api/users";
import { ChatAssistant } from "@/components/chatbot/ChatAssistant";
import { THEME_STORAGE_KEY, ThemeProvider, useTheme } from "@/context/ThemeContext";
import { AuditPage } from "@/features/audit/AuditPage";
import {
  I18nProvider,
  LANG_STORAGE_KEY,
  setActiveLanguageSync,
  useI18n,
} from "@/i18n/I18nContext";
import { formatDateTime, formatNumber } from "@/lib/format";

vi.mock("@/api/chatbot", () => ({
  getChatbotStatus: vi.fn(),
  sendChatMessage: vi.fn(),
}));

vi.mock("@/api/audit", () => ({
  recordClientAuditEvent: vi.fn().mockResolvedValue(null),
  exportAuditLogsCsv: vi.fn(),
  getAuditFilters: vi.fn(),
  listAuditLogs: vi.fn(),
  listModuleSessions: vi.fn(),
  verifyAuditChain: vi.fn(),
}));

vi.mock("@/api/users", () => ({
  listUserOptions: vi.fn(),
}));

function ThemeProbe() {
  const { theme, isDark, toggleTheme, setTheme } = useTheme();
  return (
    <div>
      <span data-testid="theme-value">{theme}</span>
      <span data-testid="theme-is-dark">{String(isDark)}</span>
      <button type="button" onClick={toggleTheme}>
        Toggle Theme
      </button>
      <button type="button" onClick={() => setTheme("light", "ui")}>
        Set Light
      </button>
    </div>
  );
}

function I18nProbe() {
  const { language, setLanguage, toggleLanguage, t } = useI18n();
  return (
    <div>
      <span data-testid="lang-value">{language}</span>
      <span data-testid="translated-title">{t("dashboard.title")}</span>
      <span data-testid="formatted-date">{formatDateTime("2026-01-15T14:30:00Z")}</span>
      <span data-testid="formatted-number">{formatNumber(1234567.89)}</span>
      <button type="button" onClick={toggleLanguage}>
        Toggle Language
      </button>
      <button type="button" onClick={() => setLanguage("en", "ui")}>
        Set English
      </button>
    </div>
  );
}

function ChatHarnessState() {
  const { theme } = useTheme();
  const { language } = useI18n();
  const location = useLocation();
  return (
    <div>
      <span data-testid="harness-theme">{theme}</span>
      <span data-testid="harness-lang">{language}</span>
      <span data-testid="harness-route">{location.pathname}</span>
    </div>
  );
}

describe("Lab Upgrades — Theme, Bilingual I18n, Chatbot Command Dispatch & Audit CSV", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
    document.documentElement.lang = "es";
    setActiveLanguageSync("es");
    vi.clearAllMocks();
  });

  afterEach(() => {
    window.localStorage.clear();
    setActiveLanguageSync("es");
  });

  it("manages dark/light theme defaults, DOM .dark class, and localStorage persistence", async () => {
    const user = userEvent.setup();
    const { unmount } = render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>
    );

    expect(screen.getByTestId("theme-value")).toHaveTextContent("dark");
    expect(screen.getByTestId("theme-is-dark")).toHaveTextContent("true");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");

    await user.click(screen.getByRole("button", { name: "Toggle Theme" }));

    expect(screen.getByTestId("theme-value")).toHaveTextContent("light");
    expect(screen.getByTestId("theme-is-dark")).toHaveTextContent("false");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");

    // Re-mounting restores persisted light theme
    unmount();
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>
    );
    expect(screen.getByTestId("theme-value")).toHaveTextContent("light");
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    // Toggle back to dark
    await user.click(screen.getByRole("button", { name: "Toggle Theme" }));
    expect(screen.getByTestId("theme-value")).toHaveTextContent("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
  });

  it("switches ES <-> EN, updates document lang & localStorage, and localizes strings/dates/numbers", async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider>
        <I18nProbe />
      </I18nProvider>
    );

    expect(screen.getByTestId("lang-value")).toHaveTextContent("es");
    expect(document.documentElement.lang).toBe("es");
    expect(window.localStorage.getItem(LANG_STORAGE_KEY)).toBe("es");
    expect(screen.getByTestId("translated-title")).toHaveTextContent(
      "Centro de Operaciones de Seguridad (SOC)"
    );
    const esDate = screen.getByTestId("formatted-date").textContent ?? "";
    const esNumber = screen.getByTestId("formatted-number").textContent ?? "";
    expect(esDate.toLowerCase()).toContain("ene");
    expect(esNumber).toContain(",");

    await user.click(screen.getByRole("button", { name: "Set English" }));

    expect(screen.getByTestId("lang-value")).toHaveTextContent("en");
    expect(document.documentElement.lang).toBe("en");
    expect(window.localStorage.getItem(LANG_STORAGE_KEY)).toBe("en");
    expect(screen.getByTestId("translated-title")).toHaveTextContent(
      "Security Operations Center (SOC)"
    );
    const enDate = screen.getByTestId("formatted-date").textContent ?? "";
    const enNumber = screen.getByTestId("formatted-number").textContent ?? "";
    expect(enDate).toContain("Jan");
    expect(enNumber).toContain("1,234,567.89");
  });

  it("dispatches theme, language, and navigation actions from ChatAssistant and renders action badges", async () => {
    const user = userEvent.setup();

    // Start in light + Spanish so we can verify switching BOTH to dark + English + /audit
    window.localStorage.setItem(THEME_STORAGE_KEY, "light");
    window.localStorage.setItem(LANG_STORAGE_KEY, "es");

    vi.mocked(chatbotApi.getChatbotStatus).mockResolvedValue({
      active_provider: "openai",
      active_model: "gpt-4o-mini",
      openai_configured: true,
      gemini_configured: false,
      fallback_models: ["deterministic-v1"],
      max_tokens: 1024,
    });

    vi.mocked(chatbotApi.sendChatMessage).mockResolvedValueOnce({
      reply: "Switched to dark mode, English language, and navigated to the Audit Log.",
      actions: [
        { type: "set_theme", value: "dark", label: "Theme: Dark" },
        { type: "set_language", value: "en", label: "Language: English" },
        { type: "navigate", value: "/audit", label: "Navigate: /audit" },
      ],
      provider: "openai",
      model: "gpt-4o-mini",
      input_mode: "text",
      usage_tokens: 142,
      degraded: false,
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    render(
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <I18nProvider>
            <MemoryRouter
              initialEntries={["/dashboard"]}
              future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
            >
              <ChatHarnessState />
              <Routes>
                <Route path="/dashboard" element={<div>Dashboard Route</div>} />
                <Route path="/audit" element={<div>Audit Log Route</div>} />
              </Routes>
              <ChatAssistant />
            </MemoryRouter>
          </I18nProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    expect(screen.getByTestId("harness-theme")).toHaveTextContent("light");
    expect(screen.getByTestId("harness-lang")).toHaveTextContent("es");
    expect(screen.getByTestId("harness-route")).toHaveTextContent("/dashboard");

    // Open assistant drawer
    await user.click(
      screen.getByRole("button", { name: /Abrir asistente SOC con voz y texto/i })
    );

    expect(await screen.findByText(/OpenAI · gpt-4o-mini/i)).toBeInTheDocument();

    const composer = screen.getByPlaceholderText(/Escribe un comando o consulta SOC/i);
    await user.type(composer, "Modo oscuro y cambia a inglés");
    await user.click(screen.getByRole("button", { name: /^Enviar$/i }));

    await waitFor(() => {
      expect(chatbotApi.sendChatMessage).toHaveBeenCalledWith(
        expect.objectContaining({
          message: "Modo oscuro y cambia a inglés",
          input_mode: "text",
          ui_state: { theme: "light", language: "es", route: "/dashboard" },
        })
      );
    });

    await waitFor(() => {
      expect(screen.getByTestId("harness-theme")).toHaveTextContent("dark");
      expect(screen.getByTestId("harness-lang")).toHaveTextContent("en");
      expect(screen.getByTestId("harness-route")).toHaveTextContent("/audit");
    });

    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(document.documentElement.lang).toBe("en");
    expect(screen.getByText("Audit Log Route")).toBeInTheDocument();

    const actionBadges = screen.getAllByTestId("chatbot-action-badge");
    expect(actionBadges).toHaveLength(3);
    expect(screen.getByText("Theme: Dark")).toBeInTheDocument();
    expect(screen.getByText("Language: English")).toBeInTheDocument();
    expect(screen.getByText("Navigate: /audit")).toBeInTheDocument();
  });

  it("exports filtered audit logs as CSV from AuditPage", async () => {
    const user = userEvent.setup();
    vi.mocked(usersApi.listUserOptions).mockResolvedValue([]);
    vi.mocked(auditApi.getAuditFilters).mockResolvedValue({
      modules: ["auth", "ui", "chatbot"],
      actions: ["login", "theme_change"],
    });
    vi.mocked(auditApi.listAuditLogs).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      pages: 1,
    });
    vi.mocked(auditApi.listModuleSessions).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      pages: 1,
    });
    vi.mocked(auditApi.exportAuditLogsCsv).mockResolvedValueOnce({
      filename: "sentinelx-audit-logs.csv",
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <I18nProvider>
          <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <AuditPage />
          </MemoryRouter>
        </I18nProvider>
      </QueryClientProvider>
    );

    const exportBtn = await screen.findByRole("button", { name: /Exportar CSV/i });
    await user.click(exportBtn);

    await waitFor(() => {
      expect(auditApi.exportAuditLogsCsv).toHaveBeenCalledWith({
        module: undefined,
        action: undefined,
        username: undefined,
        result: undefined,
        limit: 5000,
      });
    });
  });
});
