import { getActiveLanguage } from "@/i18n/I18nContext";
import type {
  AiAnalysisStatus,
  AiProvider,
  AuditResult,
  CaseStatus,
  Confidence,
  ConnectionStatus,
  CorrelationStatus,
  EventType,
  GroupKeyType,
  IncidentActionType,
  IntegrationType,
  IocType,
  Language,
  NotificationChannel,
  NotificationStatus,
  OperationalStatus,
  RunStatus,
  RunTrigger,
  ServiceName,
  ServiceStatus,
  Severity,
  SimulationScenario,
  SourceType,
  TraceStage,
} from "@/types/api";

export const SOURCE_TYPE_LABELS: Record<SourceType, string> = {
  vpn: "VPN corporativa",
  edr: "EDR / Endpoint",
  firewall: "Firewall / IDS",
  active_directory: "Active Directory",
  other: "Otra fuente",
};

const SOURCE_TYPE_LABELS_EN: Record<SourceType, string> = {
  vpn: "Corporate VPN",
  edr: "EDR / Endpoint",
  firewall: "Firewall / IDS",
  active_directory: "Active Directory",
  other: "Other source",
};

export const INTEGRATION_TYPE_LABELS: Record<IntegrationType, string> = {
  webhook: "Webhook HTTP",
  syslog: "Syslog",
  api_pull: "Extracción API",
  file_import: "Importación de archivo",
  simulated: "Simulada (DEMO)",
};

export const CONNECTION_STATUS_LABELS: Record<ConnectionStatus, string> = {
  connected: "Conectada",
  disconnected: "Desconectada",
  error: "Con error",
  unknown: "Sin verificar",
};

const CONNECTION_STATUS_LABELS_EN: Record<ConnectionStatus, string> = {
  connected: "Connected",
  disconnected: "Disconnected",
  error: "Error",
  unknown: "Unverified",
};

export const OPERATIONAL_STATUS_LABELS: Record<OperationalStatus, string> = {
  active: "Activa",
  inactive: "Inactiva",
  maintenance: "En mantenimiento",
};

const OPERATIONAL_STATUS_LABELS_EN: Record<OperationalStatus, string> = {
  active: "Active",
  inactive: "Inactive",
  maintenance: "Maintenance",
};

export const SEVERITY_LABELS: Record<Severity, string> = {
  info: "Informativa",
  low: "Baja",
  medium: "Media",
  high: "Alta",
  critical: "Crítica",
};

const SEVERITY_LABELS_EN: Record<Severity, string> = {
  info: "Info",
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

export const SEVERITY_STYLES: Record<Severity, string> = {
  info: "bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800/80 dark:text-slate-300 dark:border-slate-700",
  low: "bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/70 dark:text-sky-300 dark:border-sky-800/70",
  medium: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/70 dark:text-amber-300 dark:border-amber-800/70",
  high: "bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-950/70 dark:text-orange-300 dark:border-orange-800/70",
  critical: "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/80 dark:text-rose-300 dark:border-rose-800/80",
};

export const SEVERITY_DOT_COLORS: Record<Severity, string> = {
  info: "bg-slate-500 dark:bg-slate-400",
  low: "bg-sky-500 dark:bg-sky-400",
  medium: "bg-amber-500 dark:bg-amber-400",
  high: "bg-orange-500 dark:bg-orange-400",
  critical: "bg-rose-600 dark:bg-rose-500",
};

export const SEVERITY_HEX_COLORS: Record<Severity, string> = {
  info: "#94a3b8",
  low: "#38bdf8",
  medium: "#fbbf24",
  high: "#fb923c",
  critical: "#f43f5e",
};

export const CASE_STATUS_LABELS: Record<CaseStatus, string> = {
  new: "Nueva",
  investigating: "En investigación",
  confirmed: "Confirmada",
  dismissed: "Descartada",
  resolved: "Resuelta",
};

const CASE_STATUS_LABELS_EN: Record<CaseStatus, string> = {
  new: "New",
  investigating: "Investigating",
  confirmed: "Confirmed",
  dismissed: "Dismissed",
  resolved: "Resolved",
};

export const CASE_STATUS_STYLES: Record<CaseStatus, string> = {
  new: "bg-cyan-50 text-cyan-800 border-cyan-200 dark:bg-cyan-950/70 dark:text-cyan-300 dark:border-cyan-800/70",
  investigating: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/70 dark:text-amber-300 dark:border-amber-800/70",
  confirmed: "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/70 dark:text-rose-300 dark:border-rose-800/70",
  dismissed: "bg-slate-100 text-slate-600 border-slate-300 dark:bg-slate-800/80 dark:text-slate-400 dark:border-slate-700",
  resolved: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-300 dark:border-emerald-800/70",
};

export const CORRELATION_STATUS_LABELS: Record<CorrelationStatus, string> = {
  new: "Nueva",
  reviewed: "Revisada",
  false_positive: "Falso positivo",
};

const CORRELATION_STATUS_LABELS_EN: Record<CorrelationStatus, string> = {
  new: "New",
  reviewed: "Reviewed",
  false_positive: "False positive",
};

export const CORRELATION_STATUS_STYLES: Record<CorrelationStatus, string> = {
  new: "bg-cyan-50 text-cyan-800 border-cyan-200 dark:bg-cyan-950/70 dark:text-cyan-300 dark:border-cyan-800/70",
  reviewed: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-300 dark:border-emerald-800/70",
  false_positive: "bg-slate-100 text-slate-600 border-slate-300 dark:bg-slate-800/80 dark:text-slate-400 dark:border-slate-700",
};

export const GROUP_KEY_TYPE_LABELS: Record<GroupKeyType, string> = {
  src_ip: "IP de origen",
  username: "Usuario",
  hostname: "Equipo (hostname)",
};

const GROUP_KEY_TYPE_LABELS_EN: Record<GroupKeyType, string> = {
  src_ip: "Source IP",
  username: "Username",
  hostname: "Host (hostname)",
};

export const RUN_TRIGGER_LABELS: Record<RunTrigger, string> = {
  scheduler: "Planificador interno",
  n8n: "Orquestador n8n",
  manual: "Ejecución manual",
};

const RUN_TRIGGER_LABELS_EN: Record<RunTrigger, string> = {
  scheduler: "Internal scheduler",
  n8n: "n8n orchestrator",
  manual: "Manual execution",
};

export const RUN_STATUS_LABELS: Record<RunStatus, string> = {
  running: "En curso",
  success: "Completada",
  failed: "Fallida",
};

const RUN_STATUS_LABELS_EN: Record<RunStatus, string> = {
  running: "Running",
  success: "Completed",
  failed: "Failed",
};

export const AUDIT_RESULT_LABELS: Record<AuditResult, string> = {
  success: "Exitoso",
  failure: "Fallido",
  denied: "Denegado",
};

const AUDIT_RESULT_LABELS_EN: Record<AuditResult, string> = {
  success: "Success",
  failure: "Failure",
  denied: "Denied",
};

export const AUDIT_RESULT_STYLES: Record<AuditResult, string> = {
  success: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-300 dark:border-emerald-800/70",
  failure: "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/70 dark:text-rose-300 dark:border-rose-800/70",
  denied: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/70 dark:text-amber-300 dark:border-amber-800/70",
};

export const NOTIFICATION_CHANNEL_LABELS: Record<NotificationChannel, string> = {
  in_app: "En aplicación",
  slack: "Slack",
  email: "Correo electrónico",
};

export const NOTIFICATION_STATUS_LABELS: Record<NotificationStatus, string> = {
  pending: "Pendiente",
  sent: "Enviada",
  failed: "Fallida",
  simulated: "Simulada",
};

const NOTIFICATION_STATUS_LABELS_EN: Record<NotificationStatus, string> = {
  pending: "Pending",
  sent: "Sent",
  failed: "Failed",
  simulated: "Simulated",
};

export const NOTIFICATION_STATUS_STYLES: Record<NotificationStatus, string> = {
  pending: "bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
  sent: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-300 dark:border-emerald-800/70",
  failed: "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/70 dark:text-rose-300 dark:border-rose-800/70",
  simulated: "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/70 dark:text-indigo-300 dark:border-indigo-800/70",
};

export const SERVICE_STATUS_LABELS: Record<ServiceStatus, string> = {
  up: "Operativo",
  down: "Inactivo",
  degraded: "Degradado",
  not_configured: "No configurado",
  simulated: "Simulado",
};

const SERVICE_STATUS_LABELS_EN: Record<ServiceStatus, string> = {
  up: "Operational",
  down: "Down",
  degraded: "Degraded",
  not_configured: "Not configured",
  simulated: "Simulated",
};

export const SERVICE_STATUS_STYLES: Record<ServiceStatus, string> = {
  up: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-300 dark:border-emerald-800/70",
  down: "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/70 dark:text-rose-300 dark:border-rose-800/70",
  degraded: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/70 dark:text-amber-300 dark:border-amber-800/70",
  not_configured: "bg-slate-100 text-slate-600 border-slate-300 dark:bg-slate-800/80 dark:text-slate-400 dark:border-slate-700",
  simulated: "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/70 dark:text-indigo-300 dark:border-indigo-800/70",
};

export const SERVICE_NAME_LABELS: Record<ServiceName, string> = {
  postgresql: "PostgreSQL",
  ollama: "Motor IA (Ollama)",
  n8n: "Orquestador n8n",
  slack: "Conector Slack",
  langflow: "LangFlow",
  scheduler: "Planificador interno",
};

const SERVICE_NAME_LABELS_EN: Record<ServiceName, string> = {
  postgresql: "PostgreSQL",
  ollama: "AI Engine (Ollama)",
  n8n: "n8n Orchestrator",
  slack: "Slack Connector",
  langflow: "LangFlow",
  scheduler: "Internal Scheduler",
};

export const IOC_TYPE_LABELS: Record<IocType, string> = {
  ip: "Dirección IP",
  domain: "Dominio",
  hash: "Hash de archivo",
  username: "Nombre de usuario",
};

export const INCIDENT_ACTION_TYPE_LABELS: Record<IncidentActionType, string> = {
  investigation: "Investigación",
  containment: "Contención",
  eradication: "Erradicación",
  resolution: "Resolución",
  note: "Nota operativa",
};

export const EVENT_TYPE_LABELS: Record<EventType, string> = {
  auth_success: "Autenticación exitosa",
  auth_failure: "Fallo de autenticación",
  account_locked: "Cuenta bloqueada",
  privilege_change: "Cambio de privilegios",
  group_membership_change: "Cambio de membresía de grupo",
  password_change: "Cambio de contraseña",
  vpn_connect: "Conexión VPN establecida",
  vpn_disconnect: "Desconexión VPN",
  vpn_auth_failure: "Fallo de autenticación VPN",
  malware_detected: "Malware detectado",
  suspicious_process: "Proceso sospechoso",
  edr_quarantine: "Cuarentena en endpoint",
  connection_allowed: "Conexión permitida",
  connection_blocked: "Conexión bloqueada",
  port_scan: "Escaneo de puertos",
  ids_alert: "Alerta IDS/IPS",
  other: "Otro evento",
};

const EVENT_TYPE_LABELS_EN: Record<EventType, string> = {
  auth_success: "Authentication succeeded",
  auth_failure: "Authentication failure",
  account_locked: "Account locked",
  privilege_change: "Privilege change",
  group_membership_change: "Group membership change",
  password_change: "Password change",
  vpn_connect: "VPN connected",
  vpn_disconnect: "VPN disconnected",
  vpn_auth_failure: "VPN auth failure",
  malware_detected: "Malware detected",
  suspicious_process: "Suspicious process",
  edr_quarantine: "Endpoint quarantine",
  connection_allowed: "Connection allowed",
  connection_blocked: "Connection blocked",
  port_scan: "Port scan",
  ids_alert: "IDS/IPS alert",
  other: "Other event",
};

export const TRACE_STAGE_LABELS: Record<TraceStage, string> = {
  received: "Recibido",
  normalized: "Normalizado",
  deduplicated: "Deduplicación",
  stored: "Almacenado",
  correlated: "Correlacionado",
  alerted: "Alerta generada",
};

const TRACE_STAGE_LABELS_EN: Record<TraceStage, string> = {
  received: "Received",
  normalized: "Normalized",
  deduplicated: "Deduplicated",
  stored: "Stored",
  correlated: "Correlated",
  alerted: "Alert raised",
};

export const CONFIDENCE_LABELS: Record<Confidence, string> = {
  low: "Confianza baja",
  medium: "Confianza media",
  high: "Confianza alta",
};

const CONFIDENCE_LABELS_EN: Record<Confidence, string> = {
  low: "Low confidence",
  medium: "Medium confidence",
  high: "High confidence",
};

export const CONFIDENCE_STYLES: Record<Confidence, string> = {
  low: "bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
  medium: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/70 dark:text-amber-300 dark:border-amber-800/70",
  high: "bg-cyan-50 text-cyan-800 border-cyan-200 dark:bg-cyan-950/70 dark:text-cyan-300 dark:border-cyan-800/70",
};

export const AI_PROVIDER_LABELS: Record<AiProvider, string> = {
  ollama: "Ollama (LLM local)",
  deterministic: "Motor determinista (sin LLM)",
};

const AI_PROVIDER_LABELS_EN: Record<AiProvider, string> = {
  ollama: "Ollama (Local LLM)",
  deterministic: "Deterministic engine (no LLM)",
};

export const AI_ANALYSIS_STATUS_LABELS: Record<AiAnalysisStatus, string> = {
  success: "Completado",
  fallback: "Respaldo determinista",
  failed: "Fallido",
};

const AI_ANALYSIS_STATUS_LABELS_EN: Record<AiAnalysisStatus, string> = {
  success: "Completed",
  fallback: "Deterministic fallback",
  failed: "Failed",
};

export const SIMULATION_SCENARIO_META: Record<
  SimulationScenario,
  { label: string; description: string; sources: string }
> = {
  campaign: {
    label: "Campaña multi-etapa coordinada",
    description:
      "Simula reconocimiento de red, fallos de autenticación en AD, acceso VPN exitoso, ejecución sospechosa en EDR y escalamiento de privilegios.",
    sources: "Firewall + Active Directory + VPN + EDR",
  },
  bruteforce_vpn: {
    label: "Fuerza bruta y compromiso vía VPN",
    description:
      "Genera múltiples fallos de inicio de sesión en Active Directory y VPN seguidos de una conexión remota exitosa para el mismo usuario.",
    sources: "Active Directory + VPN",
  },
  recon: {
    label: "Reconocimiento externo e intento de intrusión",
    description:
      "Inyecta escaneo de puertos y bloqueos en firewall seguidos de intentos de autenticación sobre pasarela VPN desde la misma IP origen.",
    sources: "Firewall + VPN",
  },
  lateral_movement: {
    label: "Compromiso de endpoint y movimiento lateral",
    description:
      "Registra detección de proceso malicioso en EDR junto con modificación de grupos privilegiados y cambios de privilegios en Active Directory.",
    sources: "EDR + Active Directory",
  },
  noise: {
    label: "Tráfico operativo basal (ruido benigno)",
    description:
      "Genera eventos aislados normales (conexiones permitidas, inicios de sesión legítimos) que no deben disparar alertas multi-fuente.",
    sources: "Fuentes aisladas",
  },
};

const SIMULATION_SCENARIO_META_EN: Record<
  SimulationScenario,
  { label: string; description: string; sources: string }
> = {
  campaign: {
    label: "Coordinated multi-stage campaign",
    description:
      "Simulates network recon, AD auth failures, successful VPN login, suspicious EDR process execution, and privilege escalation.",
    sources: "Firewall + Active Directory + VPN + EDR",
  },
  bruteforce_vpn: {
    label: "Brute force & VPN compromise",
    description:
      "Generates repeated Active Directory and VPN login failures followed by a successful remote login for the same user.",
    sources: "Active Directory + VPN",
  },
  recon: {
    label: "External recon & intrusion attempt",
    description:
      "Injects port scans and firewall blocks followed by VPN gateway authentication attempts from the same source IP.",
    sources: "Firewall + VPN",
  },
  lateral_movement: {
    label: "Endpoint compromise & lateral movement",
    description:
      "Logs malicious EDR process execution together with privileged group membership and privilege modifications in Active Directory.",
    sources: "EDR + Active Directory",
  },
  noise: {
    label: "Baseline traffic (benign noise)",
    description:
      "Generates isolated normal events (allowed connections, legitimate logins) that should not trigger multi-source alerts.",
    sources: "Isolated sources",
  },
};

export const PERMISSION_MODULE_LABELS: Record<string, string> = {
  dashboard: "Dashboard operacional",
  events: "Eventos de seguridad",
  sources: "Fuentes de datos",
  correlations: "Correlaciones",
  rules: "Reglas de correlación",
  alerts: "Alertas",
  incidents: "Incidentes",
  ai: "Inteligencia artificial",
  reports: "Reportes",
  users: "Usuarios",
  roles: "Roles y permisos",
  audit: "Bitácora y auditoría",
  config: "Configuración del sistema",
  iocs: "Catálogo IoC",
  notifications: "Notificaciones",
  health: "Salud de servicios",
  sessions: "Sesiones activas",
  auth: "Autenticación",
  ui: "Interfaz y preferencias",
  chatbot: "Asistente IA (Chatbot)",
};

const PERMISSION_MODULE_LABELS_EN: Record<string, string> = {
  dashboard: "Operational Dashboard",
  events: "Security Events",
  sources: "Data Sources",
  correlations: "Correlations",
  rules: "Correlation Rules",
  alerts: "Alerts",
  incidents: "Incidents",
  ai: "Artificial Intelligence",
  reports: "Reports",
  users: "Users",
  roles: "Roles & Permissions",
  audit: "Audit Log",
  config: "System Settings",
  iocs: "IoC Catalog",
  notifications: "Notifications",
  health: "Service Health",
  sessions: "Active Sessions",
  auth: "Authentication",
  ui: "UI & Preferences",
  chatbot: "AI Assistant (Chatbot)",
};

export const CONFIG_CATEGORY_LABELS: Record<string, string> = {
  correlation: "Motor de correlación",
  ai: "Inteligencia artificial (LangChain / Ollama)",
  notifications: "Notificaciones y canales",
  platform: "Identidad de plataforma",
  security: "Seguridad y control de acceso",
};

export const ROLE_DISPLAY_FALLBACK: Record<string, string> = {
  admin: "Administrador",
  soc_analyst: "Analista SOC",
  supervisor: "Supervisor",
  auditor: "Auditor",
};

const ROLE_DISPLAY_FALLBACK_EN: Record<string, string> = {
  admin: "Administrator",
  soc_analyst: "SOC Analyst",
  supervisor: "Supervisor",
  auditor: "Auditor",
};

export function getSourceTypeLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? SOURCE_TYPE_LABELS_EN : SOURCE_TYPE_LABELS;
  return map[value as SourceType] ?? value;
}

export function getEventTypeLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? EVENT_TYPE_LABELS_EN : EVENT_TYPE_LABELS;
  return map[value as EventType] ?? value;
}

export function getSeverityLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? SEVERITY_LABELS_EN : SEVERITY_LABELS;
  return map[value as Severity] ?? value;
}

export function getCaseStatusLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? CASE_STATUS_LABELS_EN : CASE_STATUS_LABELS;
  return map[value as CaseStatus] ?? value;
}

export function getCorrelationStatusLabel(
  value: string,
  lang: Language = getActiveLanguage()
): string {
  const map = lang === "en" ? CORRELATION_STATUS_LABELS_EN : CORRELATION_STATUS_LABELS;
  return map[value as CorrelationStatus] ?? value;
}

export function getServiceStatusLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? SERVICE_STATUS_LABELS_EN : SERVICE_STATUS_LABELS;
  return map[value as ServiceStatus] ?? value;
}

export function getServiceNameLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? SERVICE_NAME_LABELS_EN : SERVICE_NAME_LABELS;
  return map[value as ServiceName] ?? value;
}

export function getAuditResultLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? AUDIT_RESULT_LABELS_EN : AUDIT_RESULT_LABELS;
  return map[value as AuditResult] ?? value;
}

export function getNotificationStatusLabel(
  value: string,
  lang: Language = getActiveLanguage()
): string {
  const map = lang === "en" ? NOTIFICATION_STATUS_LABELS_EN : NOTIFICATION_STATUS_LABELS;
  return map[value as NotificationStatus] ?? value;
}

export function getConnectionStatusLabel(
  value: string,
  lang: Language = getActiveLanguage()
): string {
  const map = lang === "en" ? CONNECTION_STATUS_LABELS_EN : CONNECTION_STATUS_LABELS;
  return map[value as ConnectionStatus] ?? value;
}

export function getOperationalStatusLabel(
  value: string,
  lang: Language = getActiveLanguage()
): string {
  const map = lang === "en" ? OPERATIONAL_STATUS_LABELS_EN : OPERATIONAL_STATUS_LABELS;
  return map[value as OperationalStatus] ?? value;
}

export function getGroupKeyTypeLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? GROUP_KEY_TYPE_LABELS_EN : GROUP_KEY_TYPE_LABELS;
  return map[value as GroupKeyType] ?? value;
}

export function getRunTriggerLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? RUN_TRIGGER_LABELS_EN : RUN_TRIGGER_LABELS;
  return map[value as RunTrigger] ?? value;
}

export function getRunStatusLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? RUN_STATUS_LABELS_EN : RUN_STATUS_LABELS;
  return map[value as RunStatus] ?? value;
}

export function getTraceStageLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? TRACE_STAGE_LABELS_EN : TRACE_STAGE_LABELS;
  return map[value as TraceStage] ?? value;
}

export function getConfidenceLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? CONFIDENCE_LABELS_EN : CONFIDENCE_LABELS;
  return map[value as Confidence] ?? value;
}

export function getAiProviderLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? AI_PROVIDER_LABELS_EN : AI_PROVIDER_LABELS;
  return map[value as AiProvider] ?? value;
}

export function getAiAnalysisStatusLabel(
  value: string,
  lang: Language = getActiveLanguage()
): string {
  const map = lang === "en" ? AI_ANALYSIS_STATUS_LABELS_EN : AI_ANALYSIS_STATUS_LABELS;
  return map[value as AiAnalysisStatus] ?? value;
}

export function getRoleLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? ROLE_DISPLAY_FALLBACK_EN : ROLE_DISPLAY_FALLBACK;
  return map[value] ?? value;
}

export function getModuleLabel(value: string, lang: Language = getActiveLanguage()): string {
  const map = lang === "en" ? PERMISSION_MODULE_LABELS_EN : PERMISSION_MODULE_LABELS;
  return map[value] ?? value;
}

export function getSimulationScenarioMeta(
  scenario: SimulationScenario,
  lang: Language = getActiveLanguage()
): { label: string; description: string; sources: string } {
  const map = lang === "en" ? SIMULATION_SCENARIO_META_EN : SIMULATION_SCENARIO_META;
  return map[scenario];
}
