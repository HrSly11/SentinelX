import { Bot, GitBranch, KeyRound, Network, Scale, ShieldCheck, Siren } from "lucide-react";
import { PageHeader } from "@/components/common/PageHeader";
import { SeverityBadge } from "@/components/common/SeverityBadge";
import { CaseStatusBadge } from "@/components/common/StatusBadge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/Surface";

import { useI18n } from "@/i18n/I18nContext";

export function HelpPage() {
  const { t } = useI18n();
  return (
    <div className="space-y-6">
      <PageHeader
        title={t("help.title")}
        description={t("help.description")}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Caso 03 Workflow */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Network className="h-4 w-4 text-cyan-400" />
              Flujo de correlación multi-fuente (Caso 03)
            </CardTitle>
            <CardDescription>
              Detección de ataques coordinados cruzando sensores heterogéneos
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs text-slate-300 leading-relaxed">
            <p>
              Los SIEM tradicionales evalúan reglas aisladas por sensor. <strong>SentinelX</strong>{" "}
              normaliza la telemetría de <strong>VPN, EDR, Firewall y Active Directory</strong> hacia
              un esquema común, descarta eventos duplicados por huella SHA-256 (24 h) y ejecuta el
              siguiente ciclo cada 15 minutos:
            </p>
            <ol className="list-decimal space-y-1.5 pl-5 text-slate-300">
              <li>
                <strong>Extracción:</strong> selección de eventos no duplicados dentro de la ventana
                activa (15 min por defecto).
              </li>
              <li>
                <strong>Agrupación:</strong> cruce por entidad pivote (<code className="font-mono">src_ip</code>,{" "}
                <code className="font-mono">username</code> o <code className="font-mono">hostname</code>)
                respetando listas blancas.
              </li>
              <li>
                <strong>Evaluación multi-fuente:</strong> un grupo aislado de una sola fuente nunca
                dispara correlación; se exigen al menos 2 fuentes distintas y las condiciones de la
                regla activa.
              </li>
              <li>
                <strong>Narrativa contextual:</strong> LangChain + Ollama sintetizan hechos,
                inferencias, técnicas MITRE ATT&CK y recomendaciones.
              </li>
              <li>
                <strong>Alertamiento y auditoría:</strong> creación automática de alerta, despacho a
                Slack e inscripción en la bitácora hash-chain.
              </li>
            </ol>
          </CardContent>
        </Card>

        {/* ISO 27001 & AI Guardrails */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Scale className="h-4 w-4 text-cyan-400" />
              ISO/IEC 27001:2022 A.8.16 y salvaguardas de IA
            </CardTitle>
            <CardDescription>
              Monitoreo continuo auditable y prevención de alucinaciones
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs text-slate-300 leading-relaxed">
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
              <p className="font-semibold text-cyan-300">
                Control A.8.16 — Actividades de monitoreo
              </p>
              <p className="mt-1 text-slate-400">
                Las redes, sistemas y aplicaciones se supervisan para detectar comportamientos
                anómalos y ejecutar acciones de respuesta trazables con evidencia inmutable.
              </p>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-1.5">
              <p className="flex items-center gap-1.5 font-semibold text-emerald-300">
                <Bot className="h-3.5 w-3.5" />
                Reglas estrictas del módulo de IA
              </p>
              <ul className="list-disc space-y-1 pl-5 text-slate-400">
                <li>
                  Los eventos se delimitan como datos no confiables para mitigar{" "}
                  <em>prompt injection</em>.
                </li>
                <li>
                  Todo identificador <code className="font-mono">event_id</code> devuelto por el LLM
                  se valida contra los eventos reales; cualquier ID inexistente se descarta.
                </li>
                <li>
                  Si Ollama no está disponible o agota el tiempo de espera, opera automáticamente el{" "}
                  <strong>respaldo determinista</strong> etiquetado de forma explícita.
                </li>
              </ul>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Case Lifecycle & Severities */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Siren className="h-4 w-4 text-cyan-400" />
            Estados de casos y niveles de severidad
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-6 md:grid-cols-2">
          <div className="space-y-2">
            <p className="text-xs font-semibold text-slate-200">Ciclo de vida de alertas e incidentes</p>
            <div className="flex flex-wrap gap-2">
              <CaseStatusBadge status="new" />
              <CaseStatusBadge status="investigating" />
              <CaseStatusBadge status="confirmed" />
              <CaseStatusBadge status="dismissed" />
              <CaseStatusBadge status="resolved" />
            </div>
            <p className="text-xs text-slate-400">
              Al marcar un incidente como <strong>Resuelta</strong>, la plataforma exige registrar
              obligatoriamente el resumen técnico de resolución.
            </p>
          </div>

          <div className="space-y-2">
            <p className="text-xs font-semibold text-slate-200">Escala semántica de severidad</p>
            <div className="flex flex-wrap gap-2">
              <SeverityBadge severity="info" />
              <SeverityBadge severity="low" />
              <SeverityBadge severity="medium" />
              <SeverityBadge severity="high" />
              <SeverityBadge severity="critical" />
            </div>
            <p className="text-xs text-slate-400">
              Bandas de riesgo: ≥85 Crítica, ≥65 Alta, ≥40 Media, &lt;40 Baja.
            </p>
          </div>
        </CardContent>
      </Card>

      {/* RBAC Matrix */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-cyan-400" />
            Perfiles RBAC predefinidos
          </CardTitle>
          <CardDescription>Segregación de funciones entre operación, supervisión y auditoría</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Rol</TableHead>
                <TableHead>Responsabilidad principal</TableHead>
                <TableHead>Permisos clave</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell className="font-semibold text-cyan-300">Administrador</TableCell>
                <TableCell className="text-xs text-slate-300">
                  Gobierno integral de usuarios, roles, fuentes, reglas, parámetros y sesiones.
                </TableCell>
                <TableCell className="font-mono text-xs text-slate-400">Todos los permisos</TableCell>
              </TableRow>
              <TableRow>
                <TableCell className="font-semibold text-cyan-300">Analista SOC</TableCell>
                <TableCell className="text-xs text-slate-300">
                  Monitoreo, simulación DEMO, correlación, análisis IA, atención de alertas/incidentes e IoC.
                </TableCell>
                <TableCell className="font-mono text-xs text-slate-400">
                  events:*, correlations:*, alerts:*, incidents:*, ai:*, iocs:*
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell className="font-semibold text-cyan-300">Supervisor</TableCell>
                <TableCell className="text-xs text-slate-300">
                  Supervisión ejecutiva de KPIs y emisión de reportes PDF, DOCX y XLSX.
                </TableCell>
                <TableCell className="font-mono text-xs text-slate-400">
                  dashboard:read, reports:*, lectura transversal
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell className="font-semibold text-cyan-300">Auditor</TableCell>
                <TableCell className="text-xs text-slate-300">
                  Revisión independiente de la bitácora inmutable, verificación hash-chain y sesiones.
                </TableCell>
                <TableCell className="font-mono text-xs text-slate-400">
                  audit:read + lectura sin modificación
                </TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900/60 px-4 py-3 text-xs text-slate-400">
        <span className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          Consulte <code className="font-mono text-slate-300">docs/07-manual-usuario.md</code> para
          la guía paso a paso completa.
        </span>
        <span className="flex items-center gap-1 font-mono">
          <GitBranch className="h-3.5 w-3.5" />
          SentinelX v1.0
        </span>
      </div>
    </div>
  );
}
