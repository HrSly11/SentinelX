import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "@/auth/AuthContext";

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-950 text-slate-300">
        <div className="flex items-center gap-3 rounded-lg border border-slate-800 bg-slate-900/80 px-6 py-4 shadow-xl">
          <ShieldAlert className="h-5 w-5 animate-pulse text-cyan-400" />
          <span className="text-sm font-medium">Verificando sesión de seguridad...</span>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
}
