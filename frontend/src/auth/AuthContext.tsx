import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import * as authApi from "@/api/auth";
import {
  clearAuthTokens,
  getRefreshToken,
  registerAuthClearedListener,
  setTokens,
} from "@/api/client";
import type { LoginRequest, PermissionCode, UserMe } from "@/types/api";

export interface AuthContextValue {
  user: UserMe | null;
  isLoading: boolean;
  login: (credentials: LoginRequest) => Promise<UserMe>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<UserMe | null>;
  hasPermission: (permission: PermissionCode | string) => boolean;
  hasAnyPermission: (permissions: Array<PermissionCode | string>) => boolean;
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined);

interface AuthProviderProps {
  children: ReactNode;
  initialUser?: UserMe | null;
  skipBootstrap?: boolean;
}

export function AuthProvider({
  children,
  initialUser = null,
  skipBootstrap = false,
}: AuthProviderProps) {
  const [user, setUser] = useState<UserMe | null>(initialUser);
  const [isLoading, setIsLoading] = useState<boolean>(!skipBootstrap && initialUser === null);
  const queryClient = useQueryClient();

  useEffect(() => {
    registerAuthClearedListener(() => {
      setUser(null);
      queryClient.clear();
    });
    return () => registerAuthClearedListener(null);
  }, [queryClient]);

  useEffect(() => {
    if (skipBootstrap) {
      setIsLoading(false);
      return;
    }

    let active = true;
    const storedRefresh = getRefreshToken();
    if (!storedRefresh) {
      setIsLoading(false);
      return;
    }

    authApi
      .refreshSession(storedRefresh)
      .then((res) => {
        if (!active) return;
        setTokens(res.access_token, res.refresh_token);
        setUser(res.user);
      })
      .catch(() => {
        if (!active) return;
        clearAuthTokens(false);
        setUser(null);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [skipBootstrap]);

  const login = useCallback(
    async (credentials: LoginRequest): Promise<UserMe> => {
      const data = await authApi.login(credentials);
      setTokens(data.access_token, data.refresh_token);
      setUser(data.user);
      queryClient.clear();
      return data.user;
    },
    [queryClient]
  );

  const logout = useCallback(async (): Promise<void> => {
    const refresh = getRefreshToken();
    try {
      await authApi.logout(refresh);
    } catch {
      // Proceed with local cleanup even if server session was already revoked
    } finally {
      clearAuthTokens(false);
      setUser(null);
      queryClient.clear();
    }
  }, [queryClient]);

  const refreshMe = useCallback(async (): Promise<UserMe | null> => {
    try {
      const me = await authApi.getMe();
      setUser(me);
      return me;
    } catch {
      return null;
    }
  }, []);

  const permissionSet = useMemo(() => new Set(user?.permissions ?? []), [user]);
  const isAdmin = useMemo(() => Boolean(user?.roles?.includes("admin")), [user]);

  const hasPermission = useCallback(
    (permission: PermissionCode | string): boolean => {
      if (!user) return false;
      if (isAdmin) return true;
      return permissionSet.has(permission);
    },
    [user, isAdmin, permissionSet]
  );

  const hasAnyPermission = useCallback(
    (permissions: Array<PermissionCode | string>): boolean => {
      if (!user) return false;
      if (isAdmin) return true;
      return permissions.some((p) => permissionSet.has(p));
    },
    [user, isAdmin, permissionSet]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      login,
      logout,
      refreshMe,
      hasPermission,
      hasAnyPermission,
    }),
    [user, isLoading, login, logout, refreshMe, hasPermission, hasAnyPermission]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth debe utilizarse dentro de AuthProvider");
  }
  return ctx;
}

export function usePermission(permission: PermissionCode | string): boolean {
  const { hasPermission } = useAuth();
  return hasPermission(permission);
}
