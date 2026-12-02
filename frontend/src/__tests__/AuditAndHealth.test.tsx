import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import * as auditApi from "@/api/audit";
import * as platformApi from "@/api/platform";
import * as usersApi from "@/api/users";
import { AuditPage } from "@/features/audit/AuditPage";
import { HealthPage } from "@/features/platform/HealthPage";

vi.mock("@/api/audit", () => ({
  getAuditFilters: vi.fn(),
  listAuditLogs: vi.fn(),
  listModuleSessions: vi.fn(),
  verifyAuditChain: vi.fn(),
}));

vi.mock("@/api/users", () => ({
  listUserOptions: vi.fn(),
}));

vi.mock("@/api/platform", () => ({
  getHealth: vi.fn(),
  getJMeterSummary: vi.fn(),
  listServicesHealth: vi.fn(),
}));

describe("AuditPage & HealthPage operational modules", () => {
  it("renders audit logs and verifies SHA-256 hash-chain integrity banner", async () => {
    const user = userEvent.setup();

    vi.mocked(usersApi.listUserOptions).mockResolvedValue([
      { id: 1, username: "admin", full_name: "Administrador SOC" },
    ]);
    vi.mocked(auditApi.getAuditFilters).mockResolvedValue({
      modules: ["auth", "correlation"],
      actions: ["login", "correlation_run"],
    });
    vi.mocked(auditApi.listAuditLogs).mockResolvedValue({
      items: [
        {
          id: 101,
          user_id: 1,
          username: "admin",
          ip_address: "127.0.0.1",
          user_agent: "Mozilla/5.0",
          module: "auth",
          action: "login",
          entity_type: "user",
          entity_id: "1",
          result: "success",
          details: { role: "admin" },
          created_at: "2026-11-04T12:00:00Z",
          hash: "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
        },
      ],
      total: 1,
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
    vi.mocked(auditApi.verifyAuditChain).mockResolvedValueOnce({
      valid: true,
      checked: 145,
      first_invalid_id: null,
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AuditPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(await screen.findByText("#101")).toBeInTheDocument();
    expect(screen.getByText("a1b2c3d4e5f6…")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Verificar integridad de cadena/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Verificación criptográfica exitosa: no existen alteraciones/i)
      ).toBeInTheDocument();
    });
  });

  it("renders all 6 monitored platform services in HealthPage", async () => {
    vi.mocked(platformApi.getHealth).mockResolvedValue({
      status: "ok",
      version: "1.0.0",
      time: "2026-11-04T12:00:00Z",
    });
    vi.mocked(platformApi.listServicesHealth).mockResolvedValue([
      { name: "postgresql", status: "up", latency_ms: 1, detail: "Conexión activa a PostgreSQL", checked_at: "2026-11-04T12:00:00Z" },
      { name: "ollama", status: "up", latency_ms: 42, detail: "Ollama operativo (qwen2.5:3b)", checked_at: "2026-11-04T12:00:00Z" },
      { name: "n8n", status: "up", latency_ms: 10, detail: "Orquestador n8n disponible", checked_at: "2026-11-04T12:00:00Z" },
      { name: "slack", status: "up", latency_ms: 7, detail: "Webhook entrante de Slack configurado y operativo", checked_at: "2026-11-04T12:00:00Z" },
      { name: "langflow", status: "up", latency_ms: 7, detail: "LangFlow disponible", checked_at: "2026-11-04T12:00:00Z" },
      { name: "scheduler", status: "up", latency_ms: 0, detail: "Planificador interno activo (cada 15 min)", checked_at: "2026-11-04T12:00:00Z" },
    ]);
    vi.mocked(platformApi.getJMeterSummary).mockResolvedValue({
      available: true,
      tool: "Apache JMeter 5.6.3",
      plan_file: "performance/jmeter/SentinelX_LoadTest_Plan.jmx",
      executed_at: "2026-11-18T23:11:31Z",
      duration_sec: 12.05,
      total_samples: 942,
      error_count: 0,
      error_rate_pct: 0.0,
      throughput_rps: 78.16,
      received_kb_per_sec: 361.4,
      avg_ms: 91.34,
      median_ms: 15.0,
      p90_ms: 120.0,
      p95_ms: 261.75,
      p99_ms: 584.44,
      min_ms: 0.0,
      max_ms: 2497.0,
      apdex: 0.9931,
      sla_passed: true,
      report_url: "/jmeter-report/index.html",
      endpoints: [],
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <HealthPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(await screen.findByText("Conexión activa a PostgreSQL")).toBeInTheDocument();
    expect(screen.getByText("Webhook entrante de Slack configurado y operativo")).toBeInTheDocument();
    expect(screen.getByText("LangFlow disponible")).toBeInTheDocument();
    expect(screen.getAllByText("Operativo")).toHaveLength(6);
  });
});
