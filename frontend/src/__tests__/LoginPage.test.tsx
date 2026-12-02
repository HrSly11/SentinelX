import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import * as authApi from "@/api/auth";
import { AuthProvider } from "@/auth/AuthContext";
import { LoginPage } from "@/features/auth/LoginPage";

vi.mock("@/api/auth", () => ({
  login: vi.fn(),
  refreshSession: vi.fn(),
  logout: vi.fn(),
  getMe: vi.fn(),
}));

describe("LoginPage validation and submission flow", () => {
  function setup() {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter
          initialEntries={["/login"]}
          future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
        >
          <AuthProvider skipBootstrap>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/dashboard" element={<div>Vista Dashboard Autenticada</div>} />
            </Routes>
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );
  }

  it("validates required fields before calling login API", async () => {
    const user = userEvent.setup();
    setup();

    await user.click(screen.getByRole("button", { name: /Iniciar sesión segura/i }));

    expect(await screen.findByText("Ingrese su nombre de usuario.")).toBeInTheDocument();
    expect(await screen.findByText("Ingrese su contraseña.")).toBeInTheDocument();
    expect(authApi.login).not.toHaveBeenCalled();
  });

  it("submits credentials and redirects to dashboard on success", async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.login).mockResolvedValueOnce({
      access_token: "jwt-access-token",
      refresh_token: "jwt-refresh-token",
      token_type: "bearer",
      expires_in: 1800,
      user: {
        id: 1,
        username: "admin",
        email: "admin@sentinelx.local",
        full_name: "Administrador General",
        is_active: true,
        roles: ["admin"],
        permissions: ["dashboard:read"],
        last_login_at: null,
        created_at: "2026-11-01T00:00:00Z",
      },
    });

    setup();

    await user.type(screen.getByLabelText("Usuario"), "admin");
    await user.type(screen.getByLabelText("Contraseña"), "Admin#2026!");
    await user.click(screen.getByRole("button", { name: /Iniciar sesión segura/i }));

    await waitFor(() => {
      expect(authApi.login).toHaveBeenCalledWith({
        username: "admin",
        password: "Admin#2026!",
      });
    });

    expect(await screen.findByText("Vista Dashboard Autenticada")).toBeInTheDocument();
  });
});
