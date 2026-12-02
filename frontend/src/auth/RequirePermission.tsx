import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ShieldOff, ArrowLeft } from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import type { PermissionCode } from "@/types/api";

interface RequirePermissionProps {
  permission: PermissionCode | string;
  children: ReactNode;
}

export function RequirePermission({ permission, children }: RequirePermissionProps) {
  const { hasPermission } = useAuth();

  if (!hasPermission(permission)) {
    return (
      <div className="flex min-h-[65vh] flex-col items-center justify-center px-4 text-center">
        <div className="max-w-md rounded-xl border border-rose-900/60 bg-slate-900/90 p-8 shadow-2xl">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full border border-rose-800/60 bg-rose-950/60 text-rose-400">
            <ShieldOff className="h-7 w-7" />
          </div>
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-rose-400">
            Código HTTP 403 · Acceso restringido
          </p>
          <h1 className="mt-2 text-xl font-semibold text-slate-100">
            Permisos insuficientes para este módulo
          </h1>
          <p className="mt-2 text-sm text-slate-400">
            Su cuenta actual no cuenta con el privilegio requerido para consultar o ejecutar
            operaciones en esta sección. El intento puede quedar registrado en la bitácora de
            auditoría.
          </p>
          <div className="mt-4 rounded-md border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-slate-400">
            Permiso requerido:{" "}
            <code className="font-mono font-semibold text-cyan-300">{permission}</code>
          </div>
          <div className="mt-6 flex items-center justify-center gap-3">
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded-md bg-cyan-500 px-4 py-2 text-sm font-medium text-slate-950 transition hover:bg-cyan-400"
            >
              <ArrowLeft className="h-4 w-4" />
              Ir al panel principal
            </Link>
            <Link
              to="/profile"
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-800/70 px-4 py-2 text-sm font-medium text-slate-200 transition hover:bg-slate-800"
            >
              Ver mi perfil
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
