"""Audit, notification, configuration, IoC, health, dashboard, report and n8n schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.enums import IocType, Severity
from app.schemas.common import UserRef, UtcDatetime
from app.schemas.correlations import CorrelationOut


# --- Audit -----------------------------------------------------------------------------------
class AuditLogOut(BaseModel):
    id: int
    user_id: int | None
    username: str | None
    ip_address: str | None
    user_agent: str | None
    module: str
    action: str
    entity_type: str | None
    entity_id: str | None
    result: str
    details: dict[str, Any] | None
    created_at: UtcDatetime
    hash: str


class AuditFilters(BaseModel):
    modules: list[str]
    actions: list[str]


class AuditVerifyResult(BaseModel):
    valid: bool
    checked: int
    first_invalid_id: int | None


class ClientAuditEventIn(BaseModel):
    action: Literal[
        "theme_change",
        "language_change",
        "ui_navigation",
        "chatbot_voice_toggle",
        "ai_engine_open",
    ]
    module: Literal["ui", "chatbot"] = "ui"
    details: dict[str, Any] = Field(default_factory=dict)


class ClientAuditEventOut(BaseModel):
    recorded: bool = True
    id: int


class ModuleEnterRequest(BaseModel):
    module: str = Field(min_length=1, max_length=48, pattern=r"^[a-z0-9_\-]+$")


class ModuleEnterResult(BaseModel):
    id: int
    entered_at: UtcDatetime


class ModuleExitResult(BaseModel):
    id: int
    exited_at: UtcDatetime
    duration_seconds: int


class ModuleSessionOut(BaseModel):
    id: int
    user_id: int
    username: str
    module: str
    entered_at: UtcDatetime
    exited_at: UtcDatetime | None
    duration_seconds: int | None
    ip_address: str | None


# --- Notifications ---------------------------------------------------------------------------
class NotificationOut(BaseModel):
    id: int
    channel: str
    title: str
    message: str
    severity: str
    related_type: str | None
    related_id: int | None
    status: str
    is_read: bool
    error: str | None
    created_at: UtcDatetime
    sent_at: UtcDatetime | None


class SlackTestResult(BaseModel):
    status: str
    detail: str


# --- Configuration ---------------------------------------------------------------------------
class ConfigItemOut(BaseModel):
    key: str
    value: Any
    category: str
    description: str
    is_secret: bool
    updated_at: UtcDatetime
    updated_by: UserRef | None


class ConfigUpdate(BaseModel):
    value: Any


# --- IoC -------------------------------------------------------------------------------------
class IocOut(BaseModel):
    id: int
    ioc_type: str
    value: str
    description: str | None
    severity: str
    source: str | None
    is_active: bool
    created_at: UtcDatetime


class IocIn(BaseModel):
    ioc_type: IocType
    value: str = Field(min_length=1, max_length=512)
    description: str | None = Field(None, max_length=2000)
    severity: Severity = Severity.MEDIUM
    source: str | None = Field(None, max_length=128)
    is_active: bool = True


# --- Health ----------------------------------------------------------------------------------
class HealthOut(BaseModel):
    status: Literal["ok"] = "ok"
    version: str
    time: UtcDatetime


class ServiceHealth(BaseModel):
    name: Literal["postgresql", "ollama", "n8n", "slack", "langflow", "scheduler"]
    status: Literal["up", "down", "degraded", "not_configured", "simulated"]
    latency_ms: int | None
    detail: str
    checked_at: UtcDatetime


class JMeterEndpointMetric(BaseModel):
    label: str
    samples: int
    errors: int
    error_rate_pct: float
    avg_ms: float
    median_ms: float
    p90_ms: float
    p95_ms: float
    p99_ms: float
    min_ms: float
    max_ms: float
    throughput_rps: float
    apdex: float


class JMeterSummaryOut(BaseModel):
    available: bool
    tool: str = "Apache JMeter 5.6.3"
    plan_file: str = "performance/jmeter/SentinelX_LoadTest_Plan.jmx"
    executed_at: str | None = None
    duration_sec: float = 0.0
    total_samples: int = 0
    error_count: int = 0
    error_rate_pct: float = 0.0
    throughput_rps: float = 0.0
    received_kb_per_sec: float = 0.0
    avg_ms: float = 0.0
    median_ms: float = 0.0
    p90_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    min_ms: float = 0.0
    max_ms: float = 0.0
    apdex: float = 0.0
    sla_passed: bool = False
    report_url: str = "/jmeter-report/index.html"
    endpoints: list[JMeterEndpointMetric] = Field(default_factory=list)


# --- Dashboard -------------------------------------------------------------------------------
class Period(BaseModel):
    date_from: UtcDatetime
    date_to: UtcDatetime


class DashboardKpis(BaseModel):
    total_events: int
    correlated_events: int
    duplicate_events: int
    correlations: int
    alerts: int
    open_alerts: int
    pending_incidents: int
    critical_incidents: int
    mean_risk_score: float


class EventsBySource(BaseModel):
    source_type: str
    source_name: str
    count: int


class TimelineBucket(BaseModel):
    bucket: UtcDatetime
    total: int
    info: int
    low: int
    medium: int
    high: int
    critical: int


class SeverityCount(BaseModel):
    severity: str
    count: int


class StatusCount(BaseModel):
    status: str
    count: int


class TopIp(BaseModel):
    ip: str
    count: int
    source_types: list[str]
    max_severity: str


class SuspiciousUser(BaseModel):
    username: str
    risk_score: int
    events: int
    source_types: list[str]
    correlations: int


class DashboardSummary(BaseModel):
    period: Period
    kpis: DashboardKpis
    events_by_source: list[EventsBySource]
    events_timeline: list[TimelineBucket]
    risk_distribution: list[SeverityCount]
    alerts_by_status: list[StatusCount]
    top_ips: list[TopIp]
    suspicious_users: list[SuspiciousUser]
    recent_correlations: list[CorrelationOut]
    services: list[ServiceHealth]


# --- Reports ---------------------------------------------------------------------------------
class ReportTypeOut(BaseModel):
    key: str
    name: str
    category: Literal["operational", "executive"]
    description: str


class ReportFilters(BaseModel):
    source_type: str | None = None
    severity: Severity | None = None
    status: str | None = None


class ReportRequest(BaseModel):
    report_type: str
    format: Literal["pdf", "docx", "xlsx"]
    date_from: datetime
    date_to: datetime
    filters: ReportFilters | None = None


class GeneratedReportOut(BaseModel):
    id: int
    report_type: str
    format: str
    filters: dict[str, Any]
    file_name: str
    size_bytes: int
    generated_by: UserRef | None
    created_at: UtcDatetime


# --- n8n -------------------------------------------------------------------------------------
class N8nGroup(BaseModel):
    group_key_type: Literal["src_ip", "username", "hostname"]
    group_key_value: str = Field(min_length=1, max_length=255)
    event_ids: list[int] = Field(default_factory=list, max_length=5000)
    source_types: list[str] = Field(default_factory=list)


class N8nCorrelateRequest(BaseModel):
    groups: list[N8nGroup] = Field(default_factory=list, max_length=500)
    window_start: datetime
    window_end: datetime


class N8nCorrelationResult(BaseModel):
    correlation_id: int
    created: bool
    severity: str
    risk_score: int
    alert_id: int | None
    narrative: str
    notify_slack: bool
    slack_text: str


class N8nCorrelateResponse(BaseModel):
    run_id: int
    correlations: list[N8nCorrelationResult]


class N8nAuditRequest(BaseModel):
    action: str = Field(min_length=1, max_length=64)
    details: dict[str, Any] | None = None


class OkResponse(BaseModel):
    ok: bool = True
