import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AuthProvider } from "@/auth/AuthContext";
import { RequirePermission } from "@/auth/RequirePermission";
import type { UserMe } from "@/types/api";

function renderWithUser(user: UserMe, requiredPermission: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider initialUser={user} skipBootstrap>
          <RequirePermission permission={requiredPermission}>
            <div>Contenido protegido autorizado</div>
          </RequirePermission>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

const analystUser: UserMe = {
  id: 2,
  username: "analista",
  email: "analista@sentinelx.local",
  full_name: "Analista Turno",
  is_active: true,
  roles: ["soc_analyst"],
  permissions: ["alerts:read", "events:read"],
  last_login_at: null,
  created_at: "2026-11-01T00:00:00Z",
};

describe("RequirePermission RBAC guard", () => {
  it("renders protected children when the user holds the required permission", () => {
    renderWithUser(analystUser, "alerts:read");
    expect(screen.getByText("Contenido protegido autorizado")).toBeInTheDocument();
  });

  it("renders 403 Forbidden view when the user lacks the required permission", () => {
    renderWithUser(analystUser, "users:write");
    expect(screen.queryByText("Contenido protegido autorizado")).not.toBeInTheDocument();
    expect(screen.getByText(/Permisos insuficientes para este módulo/i)).toBeInTheDocument();
    expect(screen.getByText("users:write")).toBeInTheDocument();
  });
});
