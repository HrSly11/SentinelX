import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import * as eventsApi from "@/api/events";
import * as sourcesApi from "@/api/sources";
import { AuthProvider } from "@/auth/AuthContext";
import { EventsPage } from "@/features/events/EventsPage";
import type { UserMe } from "@/types/api";

vi.mock("@/api/events", () => ({
  listEvents: vi.fn(),
  getEvent: vi.fn(),
  getEventStats: vi.fn(),
  ingestEvents: vi.fn(),
  simulateEvents: vi.fn(),
}));

vi.mock("@/api/sources", () => ({
  listSources: vi.fn(),
}));

const analystUser: UserMe = {
  id: 2,
  username: "analista",
  email: "analista@sentinelx.local",
  full_name: "Analista SOC",
  is_active: true,
  roles: ["soc_analyst"],
  permissions: ["events:read", "events:write", "sources:read"],
  last_login_at: null,
  created_at: "2026-11-01T00:00:00Z",
};

describe("EventsPage and DEMO scenario simulator", () => {
  it("renders security events and triggers DEMO scenario simulation", async () => {
    const user = userEvent.setup();

    vi.mocked(sourcesApi.listSources).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      pages: 1,
    });

    vi.mocked(eventsApi.getEventStats).mockResolvedValue({
      by_source_type: [{ key: "firewall", count: 1 }],
      by_severity: [{ key: "high", count: 1 }],
      by_event_type: [{ key: "port_scan", count: 1 }],
    });

    vi.mocked(eventsApi.listEvents).mockResolvedValue({
      items: [
        {
          id: 501,
          source_id: 3,
          source_name: "Firewall Perimetral",
          source_type: "firewall",
          external_id: null,
          event_type: "port_scan",
          category: "network",
          severity: "high",
          occurred_at: "2026-11-03T11:00:00Z",
          received_at: "2026-11-03T11:00:01Z",
          src_ip: "203.0.113.99",
          dst_ip: "10.0.0.10",
          src_port: 51234,
          dst_port: 443,
          username: null,
          hostname: "FW-EDGE-01",
          country: "RU",
          action: "deny",
          outcome: "blocked",
          message: "Escaneo SYN detectado desde origen externo",
          is_duplicate: false,
          duplicate_of_id: null,
          ioc_match: true,
          correlated: true,
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
      pages: 1,
    });

    vi.mocked(eventsApi.simulateEvents).mockResolvedValueOnce({
      accepted: 8,
      duplicates: 0,
      rejected: 0,
      event_ids: [502, 503],
      errors: [],
    });

    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AuthProvider initialUser={analystUser} skipBootstrap>
            <EventsPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(
      await screen.findByText("Escaneo SYN detectado desde origen externo")
    ).toBeInTheDocument();
    expect(screen.getByText("EVT-501")).toBeInTheDocument();
    expect(screen.getByText("203.0.113.99")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Simular escenario \(DEMO\)/i }));
    expect(
      await screen.findByText(/Simulador de escenarios multi-fuente \(DEMO\)/i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Inyectar escenario DEMO/i }));

    await waitFor(() => {
      expect(eventsApi.simulateEvents).toHaveBeenCalledWith({
        scenario: "campaign",
        minutes_ago: 5,
      });
    });
  });
});
