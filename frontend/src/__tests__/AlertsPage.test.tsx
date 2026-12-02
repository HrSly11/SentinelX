import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import * as casesApi from "@/api/cases";
import * as usersApi from "@/api/users";
import { AuthProvider } from "@/auth/AuthContext";
import { AlertsPage } from "@/features/cases/AlertsPage";
import type { UserMe } from "@/types/api";

vi.mock("@/api/cases", () => ({
  listAlerts: vi.fn(),
}));

vi.mock("@/api/users", () => ({
  listUserOptions: vi.fn(),
}));

const socAnalyst: UserMe = {
  id: 2,
  username: "analista",
  email: "analista@sentinelx.local",
  full_name: "Laura Analista",
  is_active: true,
  roles: ["soc_analyst"],
  permissions: ["alerts:read", "alerts:write"],
  last_login_at: null,
  created_at: "2026-11-01T00:00:00Z",
};

describe("AlertsPage data-driven view", () => {
  it("renders paginated SOC alerts with severity, status, and assignee", async () => {
    vi.mocked(usersApi.listUserOptions).mockResolvedValueOnce([
      { id: 2, username: "analista", full_name: "Laura Analista" },
    ]);

    vi.mocked(casesApi.listAlerts).mockResolvedValueOnce({
      items: [
        {
          id: 42,
          title: "Compromiso de credenciales vía VPN en usuario jperez",
          description: "Múltiples fallos AD seguidos de acceso VPN",
          severity: "critical",
          status: "investigating",
          risk_score: 88,
          correlation_id: 15,
          assigned_to: { id: 2, username: "analista", full_name: "Laura Analista" },
          created_at: "2026-11-03T10:15:00Z",
          updated_at: "2026-11-03T10:20:00Z",
          resolved_at: null,
          incident_ids: [7],
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
      pages: 1,
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AuthProvider initialUser={socAnalyst} skipBootstrap>
            <AlertsPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(
      await screen.findByText("Compromiso de credenciales vía VPN en usuario jperez")
    ).toBeInTheDocument();
    expect(screen.getByText("ALR-42")).toBeInTheDocument();
    expect(screen.getByText("88/100")).toBeInTheDocument();
    expect(screen.getByText("CORR-15")).toBeInTheDocument();
  });
});
