import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import * as correlationsApi from "@/api/correlations";
import { AuthProvider } from "@/auth/AuthContext";
import { CorrelationDetailPage } from "@/features/correlations/CorrelationDetailPage";
import type { UserMe } from "@/types/api";

vi.mock("@/api/correlations", () => ({
  getCorrelation: vi.fn(),
  updateCorrelationStatus: vi.fn(),
  analyzeCorrelation: vi.fn(),
}));

const analystWithAi: UserMe = {
  id: 2,
  username: "analista",
  email: "analista@sentinelx.local",
  full_name: "Analista SOC",
  is_active: true,
  roles: ["soc_analyst"],
  permissions: ["correlations:read", "correlations:write", "ai:read", "ai:write"],
  last_login_at: null,
  created_at: "2026-11-01T00:00:00Z",
};

describe("CorrelationDetailPage deterministic AI analysis view", () => {
  it("displays explicit deterministic fallback banner, facts, MITRE patterns, and recommendations", async () => {
    vi.mocked(correlationsApi.getCorrelation).mockResolvedValueOnce({
      id: 9,
      rule_id: 1,
      rule_name: "Compromiso de credenciales vía VPN",
      group_key_type: "username",
      group_key_value: "jperez",
      window_start: "2026-11-03T10:00:00Z",
      window_end: "2026-11-03T10:15:00Z",
      source_types: ["active_directory", "vpn"],
      event_count: 4,
      risk_score: 78,
      severity: "high",
      status: "new",
      summary: "4 eventos correlacionados para usuario jperez en 2 fuentes",
      narrative: "Narrativa resumida",
      created_at: "2026-11-03T10:15:05Z",
      updated_at: "2026-11-03T10:15:05Z",
      alert_id: 42,
      has_ai_analysis: true,
      events: [
        {
          id: 101,
          source_id: 1,
          source_name: "AD Corporativo",
          source_type: "active_directory",
          external_id: "4625",
          event_type: "auth_failure",
          category: "authentication",
          severity: "medium",
          occurred_at: "2026-11-03T10:05:00Z",
          received_at: "2026-11-03T10:05:01Z",
          src_ip: "198.51.100.77",
          dst_ip: null,
          src_port: null,
          dst_port: null,
          username: "jperez",
          hostname: "DC-01",
          country: "PE",
          action: "deny",
          outcome: "failure",
          message: "Fallo de inicio de sesión Kerberos",
          is_duplicate: false,
          duplicate_of_id: null,
          ioc_match: false,
          correlated: true,
        },
      ],
      ai_analysis: {
        id: 5,
        correlation_id: 9,
        provider: "deterministic",
        model: "deterministic-v1",
        prompt_version: "1.0",
        status: "fallback",
        observed_facts: [
          {
            statement: "Se registraron intentos fallidos en Active Directory para jperez.",
            event_ids: [101],
          },
        ],
        inferences: [
          {
            statement: "Posible ataque de fuerza bruta seguido de sesión remota válida.",
            confidence: "high",
          },
        ],
        attack_patterns: [
          {
            technique_id: "T1078",
            name: "Valid Accounts",
            evidence_event_ids: [101],
          },
        ],
        risk_classification: "high",
        recommendations: ["Revocar sesiones activas de VPN para la cuenta jperez."],
        narrative: "Actividad multi-fuente detectada entre Active Directory y VPN.",
        duration_ms: 18,
        error: null,
        created_at: "2026-11-03T10:15:06Z",
      },
      graph: {
        nodes: [
          { id: "ent-1", type: "entity", label: "jperez" },
          { id: "evt-101", type: "event", label: "EVT-101 auth_failure", severity: "medium" },
          { id: "src-1", type: "source", label: "AD Corporativo", source_type: "active_directory" },
        ],
        edges: [
          { id: "e1", source: "ent-1", target: "evt-101" },
          { id: "e2", source: "evt-101", target: "src-1" },
        ],
      },
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={["/correlations/9"]}
          future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
        >
          <AuthProvider initialUser={analystWithAi} skipBootstrap>
            <Routes>
              <Route path="/correlations/:id" element={<CorrelationDetailPage />} />
            </Routes>
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(
      await screen.findByText(/Respaldo determinista activo \(sin intervención de LLM\)/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText("Se registraron intentos fallidos en Active Directory para jperez.")
    ).toBeInTheDocument();
    expect(screen.getByText("T1078")).toBeInTheDocument();
    expect(
      screen.getByText("Revocar sesiones activas de VPN para la cuenta jperez.")
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Re-analizar con IA/i })).toBeInTheDocument();
  });
});
