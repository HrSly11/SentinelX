/**
 * API types mirroring docs/02-contrato-tecnico.md (single source of truth).
 * Keep this file in sync with the backend contract 1:1.
 */

// ---------------------------------------------------------------------------
// Enumerations (section 3)
// ---------------------------------------------------------------------------
export const SOURCE_TYPES = ["vpn", "edr", "firewall", "active_directory", "other"] as const;
export type SourceType = (typeof SOURCE_TYPES)[number];

export const INTEGRATION_TYPES = ["webhook", "syslog", "api_pull", "file_import", "simulated"] as const;
export type IntegrationType = (typeof INTEGRATION_TYPES)[number];

export const CONNECTION_STATUSES = ["connected", "disconnected", "error", "unknown"] as const;
export type ConnectionStatus = (typeof CONNECTION_STATUSES)[number];

export const OPERATIONAL_STATUSES = ["active", "inactive", "maintenance"] as const;
export type OperationalStatus = (typeof OPERATIONAL_STATUSES)[number];

export const SEVERITIES = ["info", "low", "medium", "high", "critical"] as const;
export type Severity = (typeof SEVERITIES)[number];

export const CASE_STATUSES = ["new", "investigating", "confirmed", "dismissed", "resolved"] as const;
export type CaseStatus = (typeof CASE_STATUSES)[number];

export const CORRELATION_STATUSES = ["new", "reviewed", "false_positive"] as const;
export type CorrelationStatus = (typeof CORRELATION_STATUSES)[number];

export const GROUP_KEY_TYPES = ["src_ip", "username", "hostname"] as const;
export type GroupKeyType = (typeof GROUP_KEY_TYPES)[number];

export const RUN_TRIGGERS = ["scheduler", "n8n", "manual"] as const;
export type RunTrigger = (typeof RUN_TRIGGERS)[number];

export const AUDIT_RESULTS = ["success", "failure", "denied"] as const;
export type AuditResult = (typeof AUDIT_RESULTS)[number];

export const NOTIFICATION_CHANNELS = ["in_app", "slack", "email"] as const;
export type NotificationChannel = (typeof NOTIFICATION_CHANNELS)[number];

export const NOTIFICATION_STATUSES = ["pending", "sent", "failed", "simulated"] as const;
export type NotificationStatus = (typeof NOTIFICATION_STATUSES)[number];

export const SERVICE_STATUSES = ["up", "down", "degraded", "not_configured", "simulated"] as const;
export type ServiceStatus = (typeof SERVICE_STATUSES)[number];

export const IOC_TYPES = ["ip", "domain", "hash", "username"] as const;
export type IocType = (typeof IOC_TYPES)[number];

export const INCIDENT_ACTION_TYPES = ["investigation", "containment", "eradication", "resolution", "note"] as const;
export type IncidentActionType = (typeof INCIDENT_ACTION_TYPES)[number];

export const EVENT_TYPES = [
  "auth_success",
  "auth_failure",
  "account_locked",
  "privilege_change",
  "group_membership_change",
  "password_change",
  "vpn_connect",
  "vpn_disconnect",
  "vpn_auth_failure",
  "malware_detected",
  "suspicious_process",
  "edr_quarantine",
  "connection_allowed",
  "connection_blocked",
  "port_scan",
  "ids_alert",
  "other",
] as const;
export type EventType = (typeof EVENT_TYPES)[number];

export const SIMULATION_SCENARIOS = ["campaign", "bruteforce_vpn", "recon", "lateral_movement", "noise"] as const;
export type SimulationScenario = (typeof SIMULATION_SCENARIOS)[number];

export const REPORT_FORMATS = ["pdf", "docx", "xlsx"] as const;
export type ReportFormat = (typeof REPORT_FORMATS)[number];

export type RunStatus = "running" | "success" | "failed";
export type AiProvider = "ollama" | "deterministic";
export type AiAnalysisStatus = "success" | "fallback" | "failed";
export type Confidence = "low" | "medium" | "high";
export type TraceStage = "received" | "normalized" | "deduplicated" | "stored" | "correlated" | "alerted";
export type ServiceName = "postgresql" | "ollama" | "n8n" | "slack" | "langflow" | "scheduler";

export const PERMISSION_CODES = [
  "dashboard:read",
  "events:read",
  "events:write",
  "sources:read",
  "sources:write",
  "correlations:read",
  "correlations:write",
  "rules:read",
  "rules:write",
  "alerts:read",
  "alerts:write",
  "incidents:read",
  "incidents:write",
  "ai:read",
  "ai:write",
  "reports:read",
  "reports:generate",
  "users:read",
  "users:write",
  "roles:read",
  "roles:write",
  "audit:read",
  "config:read",
  "config:write",
  "iocs:read",
  "iocs:write",
  "notifications:read",
  "notifications:write",
  "health:read",
  "sessions:manage",
] as const;
export type PermissionCode = (typeof PERMISSION_CODES)[number];

// ---------------------------------------------------------------------------
// Envelopes (section 2)
// ---------------------------------------------------------------------------
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export type ApiErrorCode =
  | "validation_error"
  | "unauthorized"
  | "forbidden"
  | "not_found"
  | "conflict"
  | "rate_limited"
  | "integration_error"
  | "internal_error";

export interface ApiErrorBody {
  error: {
    code: ApiErrorCode | string;
    message: string;
    details: unknown;
  };
}

export interface PageParams {
  page?: number;
  page_size?: number;
}

// ---------------------------------------------------------------------------
// Auth (6.1)
// ---------------------------------------------------------------------------
export interface UserMe {
  id: number;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: string[];
  permissions: string[];
  last_login_at: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
  user: UserMe;
}

export interface UserSession {
  id: number;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
  last_seen_at: string | null;
  expires_at: string;
  current: boolean;
}

/** Admin sessions (6.11). Contract does not detail the shape; user fields are optional. */
export interface AdminSession extends UserSession {
  user_id?: number;
  username?: string;
  full_name?: string;
  user?: UserRef | null;
}

export interface PasswordResetRequestPayload {
  email: string;
}

export interface PasswordResetConfirmPayload {
  token: string;
  new_password: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface UpdateMeRequest {
  full_name: string;
  email: string;
}

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

// ---------------------------------------------------------------------------
// Users, roles, permissions (6.2)
// ---------------------------------------------------------------------------
export interface UserRef {
  id: number;
  username: string;
  full_name: string;
}

export interface RoleRef {
  id: number;
  name: string;
  display_name: string;
}

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: RoleRef[];
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Permission {
  id: number;
  code: string;
  module: string;
  description: string;
}

export interface Role {
  id: number;
  name: string;
  display_name: string;
  description: string;
  is_system: boolean;
  permissions: Permission[];
  user_count: number;
}

export interface UserListParams extends PageParams {
  search?: string;
  is_active?: boolean;
  role?: string;
}

export interface CreateUserRequest {
  username: string;
  email: string;
  full_name: string;
  password: string;
  role_ids: number[];
  is_active: boolean;
}

export interface UpdateUserRequest {
  email: string;
  full_name: string;
}

export interface RoleUpsertRequest {
  name: string;
  display_name: string;
  description: string;
}

// ---------------------------------------------------------------------------
// Sources (6.3)
// ---------------------------------------------------------------------------
export interface Source {
  id: number;
  name: string;
  source_type: SourceType;
  integration_type: IntegrationType;
  vendor: string | null;
  description: string | null;
  config: Record<string, unknown>;
  ingest_key_prefix: string | null;
  connection_status: ConnectionStatus;
  operational_status: OperationalStatus;
  last_sync_at: string | null;
  events_count: number;
  events_last_24h: number;
  created_at: string;
  updated_at: string;
}

export type SourceWithKey = Source & { ingest_key: string };

export interface SourceUpsertRequest {
  name: string;
  source_type: SourceType;
  integration_type: IntegrationType;
  vendor?: string | null;
  description?: string | null;
  config?: Record<string, unknown>;
  operational_status?: OperationalStatus;
}

export interface SourceListParams extends PageParams {
  source_type?: SourceType;
  operational_status?: OperationalStatus;
  search?: string;
}

export interface SourceTestResult {
  status: ConnectionStatus;
  message: string;
  checked_at: string;
}

// ---------------------------------------------------------------------------
// Ingestion & events (6.4)
// ---------------------------------------------------------------------------
export interface IngestResult {
  accepted: number;
  duplicates: number;
  rejected: number;
  event_ids: number[];
  errors: unknown[];
}

export interface SimulateRequest {
  scenario: SimulationScenario;
  minutes_ago?: number;
}

export interface SecurityEvent {
  id: number;
  source_id: number;
  source_name: string;
  source_type: SourceType;
  external_id: string | null;
  event_type: EventType | string;
  category: string;
  severity: Severity;
  occurred_at: string;
  received_at: string;
  src_ip: string | null;
  dst_ip: string | null;
  src_port: number | null;
  dst_port: number | null;
  username: string | null;
  hostname: string | null;
  country: string | null;
  action: string | null;
  outcome: string | null;
  message: string;
  is_duplicate: boolean;
  duplicate_of_id: number | null;
  ioc_match: boolean;
  correlated: boolean;
}

export interface EventCorrelationRef {
  id: number;
  severity: Severity;
  risk_score: number;
  group_key_type: GroupKeyType;
  group_key_value: string;
  created_at: string;
}

export interface EventTraceEntry {
  stage: TraceStage;
  at: string;
  detail: string;
}

export type SecurityEventDetail = SecurityEvent & {
  raw: Record<string, unknown>;
  normalized: Record<string, unknown>;
  fingerprint: string;
  ingest_channel: string;
  correlations: EventCorrelationRef[];
  trace: EventTraceEntry[];
};

export type EventSort = "occurred_at" | "-occurred_at" | "severity";

export interface EventListParams extends PageParams {
  source_id?: number;
  source_type?: SourceType;
  event_type?: string;
  severity?: Severity;
  src_ip?: string;
  username?: string;
  hostname?: string;
  date_from?: string;
  date_to?: string;
  is_duplicate?: boolean;
  correlated?: boolean;
  search?: string;
  sort?: EventSort;
}

export interface KeyCount {
  key: string;
  count: number;
}

export interface EventStats {
  by_source_type: KeyCount[];
  by_severity: KeyCount[];
  by_event_type: KeyCount[];
}

// ---------------------------------------------------------------------------
// Correlation (6.5)
// ---------------------------------------------------------------------------
export interface Correlation {
  id: number;
  rule_id: number | null;
  rule_name: string | null;
  group_key_type: GroupKeyType;
  group_key_value: string;
  window_start: string;
  window_end: string;
  source_types: string[];
  event_count: number;
  risk_score: number;
  severity: Severity;
  status: CorrelationStatus;
  summary: string;
  created_at: string;
  updated_at: string;
  alert_id: number | null;
  has_ai_analysis: boolean;
}

export interface GraphNode {
  id: string;
  type: "entity" | "event" | "source";
  label: string;
  severity?: string;
  source_type?: string;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
}

export type CorrelationDetail = Correlation & {
  narrative: string | null;
  events: SecurityEvent[];
  ai_analysis: AiAnalysis | null;
  graph: { nodes: GraphNode[]; edges: GraphEdge[] };
};

export interface CorrelationListParams extends PageParams {
  severity?: Severity;
  status?: CorrelationStatus;
  rule_id?: number;
  group_key_type?: GroupKeyType;
  search?: string;
  date_from?: string;
  date_to?: string;
}

export interface RuleCondition {
  source_type: string;
  event_types: string[];
  min_count: number;
}

export interface CorrelationRule {
  id: number;
  name: string;
  description: string;
  is_enabled: boolean;
  group_by: GroupKeyType;
  window_minutes: number;
  min_source_types: number;
  required_source_types: string[];
  conditions: RuleCondition[];
  min_events: number;
  base_severity: Severity;
  base_score: number;
  suppression_minutes: number;
  created_at: string;
  updated_at: string;
}

export type CorrelationRuleUpsert = Omit<CorrelationRule, "id" | "created_at" | "updated_at">;

export interface CorrelationRun {
  id: number;
  trigger: RunTrigger;
  started_at: string;
  finished_at: string | null;
  window_start: string;
  window_end: string;
  events_scanned: number;
  groups_evaluated: number;
  correlations_created: number;
  correlations_updated: number;
  alerts_created: number;
  status: RunStatus;
  error: string | null;
}

// ---------------------------------------------------------------------------
// AI (6.6)
// ---------------------------------------------------------------------------
export interface AiStatus {
  enabled: boolean;
  provider: "ollama";
  base_url: string;
  model: string;
  reachable: boolean;
  available_models: string[];
  langchain_version: string;
  langflow: { configured: boolean; url: string | null; reachable: boolean };
}

export interface ObservedFact {
  statement: string;
  event_ids: number[];
}

export interface Inference {
  statement: string;
  confidence: Confidence;
}

export interface AttackPattern {
  technique_id: string;
  name: string;
  evidence_event_ids: number[];
}

export interface AiAnalysis {
  id: number;
  correlation_id: number;
  provider: AiProvider;
  model: string;
  prompt_version: string;
  status: AiAnalysisStatus;
  observed_facts: ObservedFact[];
  inferences: Inference[];
  attack_patterns: AttackPattern[];
  risk_classification: Severity;
  recommendations: string[];
  narrative: string;
  duration_ms: number;
  error: string | null;
  created_at: string;
}

export interface AiTestResult {
  ok: boolean;
  model: string;
  response: string;
  duration_ms: number;
}

export interface AiAnalysisListParams extends PageParams {
  correlation_id?: number;
}

// ---------------------------------------------------------------------------
// Alerts & incidents (6.7)
// ---------------------------------------------------------------------------
export interface Alert {
  id: number;
  title: string;
  description: string;
  severity: Severity;
  status: CaseStatus;
  risk_score: number;
  correlation_id: number | null;
  assigned_to: UserRef | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  incident_ids: number[];
}

export interface HistoryEntry {
  id: number;
  user: UserRef | null;
  action: string;
  action_type?: string | null;
  field: string | null;
  old_value: string | null;
  new_value: string | null;
  comment: string | null;
  created_at: string;
}

export type AlertDetail = Alert & {
  correlation: Correlation | null;
  events: SecurityEvent[];
  ai_analysis: AiAnalysis | null;
  history: HistoryEntry[];
};

export interface CaseListParams extends PageParams {
  status?: CaseStatus;
  severity?: Severity;
  assigned_to_id?: number;
  search?: string;
  date_from?: string;
  date_to?: string;
}

export interface AlertPatchRequest {
  status?: CaseStatus;
  severity?: Severity;
  assigned_to_id?: number | null;
  comment?: string;
}

export interface CreateIncidentFromAlertRequest {
  title?: string;
  description?: string;
  severity?: Severity;
  assigned_to_id?: number | null;
}

export interface Incident {
  id: number;
  code: string;
  title: string;
  description: string;
  severity: Severity;
  status: CaseStatus;
  assigned_to: UserRef | null;
  created_by: UserRef | null;
  opened_at: string;
  resolved_at: string | null;
  resolution: string | null;
  updated_at: string;
  alert_count: number;
}

export type IncidentDetail = Incident & {
  alerts: Alert[];
  history: HistoryEntry[];
};

export interface CreateIncidentRequest {
  title: string;
  description: string;
  severity: Severity;
  assigned_to_id?: number | null;
  alert_ids?: number[];
}

export interface IncidentPatchRequest {
  status?: CaseStatus;
  severity?: Severity;
  assigned_to_id?: number | null;
  resolution?: string;
  comment?: string;
}

export interface IncidentActionRequest {
  action_type: IncidentActionType;
  description: string;
}

// ---------------------------------------------------------------------------
// Audit (6.8)
// ---------------------------------------------------------------------------
export interface AuditLog {
  id: number;
  user_id: number | null;
  username: string | null;
  ip_address: string | null;
  user_agent: string | null;
  module: string;
  action: string;
  entity_type: string | null;
  entity_id: string | number | null;
  result: AuditResult;
  details: Record<string, unknown> | null;
  created_at: string;
  hash: string;
}

export interface AuditLogParams extends PageParams {
  user_id?: number;
  username?: string;
  module?: string;
  action?: string;
  result?: AuditResult;
  date_from?: string;
  date_to?: string;
}

export interface AuditFilters {
  modules: string[];
  actions: string[];
}

export interface AuditVerifyResult {
  valid: boolean;
  checked: number;
  first_invalid_id: number | null;
}

export interface ModuleSession {
  id: number;
  user_id: number;
  username: string;
  module: string;
  entered_at: string;
  exited_at: string | null;
  duration_seconds: number | null;
  ip_address: string | null;
}

export interface ModuleSessionParams extends PageParams {
  user_id?: number;
  module?: string;
  date_from?: string;
  date_to?: string;
}

export interface ModuleEnterResponse {
  id: number;
  entered_at: string;
}

export interface ModuleExitResponse {
  id: number;
  exited_at: string;
  duration_seconds: number;
}

// ---------------------------------------------------------------------------
// Dashboard (6.9)
// ---------------------------------------------------------------------------
export interface DashboardKpis {
  total_events: number;
  correlated_events: number;
  duplicate_events: number;
  correlations: number;
  alerts: number;
  open_alerts: number;
  pending_incidents: number;
  critical_incidents: number;
  mean_risk_score: number;
}

export interface TimelineBucket {
  bucket: string;
  total: number;
  info: number;
  low: number;
  medium: number;
  high: number;
  critical: number;
}

export interface DashboardSummary {
  period: { date_from: string; date_to: string };
  kpis: DashboardKpis;
  events_by_source: { source_type: string; source_name: string; count: number }[];
  events_timeline: TimelineBucket[];
  risk_distribution: { severity: string; count: number }[];
  alerts_by_status: { status: string; count: number }[];
  top_ips: { ip: string; count: number; source_types: string[]; max_severity: string }[];
  suspicious_users: {
    username: string;
    risk_score: number;
    events: number;
    source_types: string[];
    correlations: number;
  }[];
  recent_correlations: Correlation[];
  services: ServiceHealth[];
}

export interface DashboardParams {
  date_from?: string;
  date_to?: string;
  source_type?: SourceType;
  severity?: Severity;
  status?: CaseStatus;
}

// ---------------------------------------------------------------------------
// Reports (6.10)
// ---------------------------------------------------------------------------
export interface ReportType {
  key: string;
  name: string;
  category: "operational" | "executive";
  description: string;
}

export interface ReportFilters {
  source_type?: SourceType;
  severity?: Severity;
  status?: CaseStatus;
}

export interface GenerateReportRequest {
  report_type: string;
  format: ReportFormat;
  date_from: string;
  date_to: string;
  filters?: ReportFilters;
}

export interface GeneratedReport {
  id: number;
  report_type: string;
  format: ReportFormat;
  filters: Record<string, unknown> | null;
  file_name: string;
  size_bytes: number;
  generated_by: UserRef | null;
  created_at: string;
}

// ---------------------------------------------------------------------------
// Notifications, config, IoC, health (6.11)
// ---------------------------------------------------------------------------
export interface Notification {
  id: number;
  channel: NotificationChannel;
  title: string;
  message: string;
  severity: Severity;
  related_type: string | null;
  related_id: number | null;
  status: NotificationStatus;
  is_read: boolean;
  error: string | null;
  created_at: string;
  sent_at: string | null;
}

export interface NotificationListParams extends PageParams {
  channel?: NotificationChannel;
  status?: NotificationStatus;
}

export interface MyNotificationParams extends PageParams {
  unread_only?: boolean;
}

export interface SlackTestResult {
  status: NotificationStatus | string;
  detail: string;
}

export interface ConfigItem {
  key: string;
  value: unknown;
  category: string;
  description: string;
  is_secret: boolean;
  updated_at: string;
  updated_by: UserRef | null;
}

export interface Ioc {
  id: number;
  ioc_type: IocType;
  value: string;
  description: string | null;
  severity: Severity;
  source: string | null;
  is_active: boolean;
  created_at: string;
}

export interface IocUpsertRequest {
  ioc_type: IocType;
  value: string;
  description?: string | null;
  severity: Severity;
  source?: string | null;
  is_active: boolean;
}

export interface IocListParams extends PageParams {
  ioc_type?: IocType;
  is_active?: boolean;
  search?: string;
}

export interface HealthStatus {
  status: "ok";
  version: string;
  time: string;
}

export interface ServiceHealth {
  name: ServiceName;
  status: ServiceStatus;
  latency_ms: number | null;
  detail: string;
  checked_at: string;
}

export interface JMeterEndpointMetric {
  label: string;
  samples: number;
  errors: number;
  error_rate_pct: number;
  avg_ms: number;
  median_ms: number;
  p90_ms: number;
  p95_ms: number;
  p99_ms: number;
  min_ms: number;
  max_ms: number;
  throughput_rps: number;
  apdex: number;
}

export interface JMeterSummary {
  available: boolean;
  tool: string;
  plan_file: string;
  executed_at: string | null;
  duration_sec: number;
  total_samples: number;
  error_count: number;
  error_rate_pct: number;
  throughput_rps: number;
  received_kb_per_sec: number;
  avg_ms: number;
  median_ms: number;
  p90_ms: number;
  p95_ms: number;
  p99_ms: number;
  min_ms: number;
  max_ms: number;
  apdex: number;
  sla_passed: boolean;
  report_url: string;
  endpoints: JMeterEndpointMetric[];
}

// ---------------------------------------------------------------------------
// Client Telemetry & Audit CSV Export (Lab Upgrade)
// ---------------------------------------------------------------------------
export type ClientAuditAction =
  | "theme_change"
  | "language_change"
  | "ui_navigation"
  | "chatbot_voice_toggle"
  | "ai_engine_open";

export type ClientAuditModule = "ui" | "chatbot";

export interface ClientAuditEventRequest {
  action: ClientAuditAction;
  module: ClientAuditModule;
  details?: Record<string, unknown>;
}

export interface ClientAuditEventResponse {
  recorded: boolean;
  id: number;
}

export interface AuditExportCsvParams {
  module?: string;
  action?: string;
  username?: string;
  result?: AuditResult;
  limit?: number;
}

// ---------------------------------------------------------------------------
// Voice & Text Command Chatbot (Lab Upgrade)
// ---------------------------------------------------------------------------
export type ThemeMode = "light" | "dark";
export type Language = "es" | "en";

export interface ChatHistoryItem {
  role: "user" | "assistant";
  content: string;
}

export interface ChatUiState {
  theme: ThemeMode;
  language: Language;
  route: string;
}

export interface ChatRequest {
  message: string;
  input_mode: "text" | "voice";
  ui_state: ChatUiState;
  history: ChatHistoryItem[];
}

export type ChatActionType = "set_theme" | "set_language" | "navigate" | "open_ai_engine";

export interface ChatAction {
  type: ChatActionType;
  value: string;
  label: string;
}

export interface ChatResponse {
  reply: string;
  actions: ChatAction[];
  provider: string;
  model: string;
  input_mode: "text" | "voice";
  usage_tokens: number | null;
  degraded: boolean;
}

export interface ChatbotStatusResponse {
  active_provider: string;
  active_model: string;
  openai_configured: boolean;
  gemini_configured: boolean;
  fallback_models: string[];
  max_tokens: number;
}
