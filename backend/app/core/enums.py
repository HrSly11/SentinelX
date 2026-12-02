"""Enumerations shared by models, schemas and services (exact contract values)."""

from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    """String enum whose ``str()`` is the raw value."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return str(self.value)


class SourceType(StrEnum):
    VPN = "vpn"
    EDR = "edr"
    FIREWALL = "firewall"
    ACTIVE_DIRECTORY = "active_directory"
    OTHER = "other"


class IntegrationType(StrEnum):
    WEBHOOK = "webhook"
    SYSLOG = "syslog"
    API_PULL = "api_pull"
    FILE_IMPORT = "file_import"
    SIMULATED = "simulated"


class ConnectionStatus(StrEnum):
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"
    UNKNOWN = "unknown"


class OperationalStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


SEVERITY_ORDER: dict[str, int] = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
SEVERITY_WEIGHTS: dict[str, int] = {"info": 0, "low": 2, "medium": 5, "high": 10, "critical": 15}


def max_severity(*values: str | None) -> str:
    """Return the highest severity among the given values (default ``info``)."""
    present = [v for v in values if v in SEVERITY_ORDER]
    if not present:
        return Severity.INFO.value
    return max(present, key=lambda v: SEVERITY_ORDER[v])


def severity_at_least(value: str, threshold: str) -> bool:
    """True when ``value`` is greater than or equal to ``threshold``."""
    return SEVERITY_ORDER.get(value, 0) >= SEVERITY_ORDER.get(threshold, 0)


class CaseStatus(StrEnum):
    NEW = "new"
    INVESTIGATING = "investigating"
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"
    RESOLVED = "resolved"


OPEN_CASE_STATUSES = ("new", "investigating", "confirmed")
CLOSED_CASE_STATUSES = ("dismissed", "resolved")


class CorrelationStatus(StrEnum):
    NEW = "new"
    REVIEWED = "reviewed"
    FALSE_POSITIVE = "false_positive"


class GroupKeyType(StrEnum):
    SRC_IP = "src_ip"
    USERNAME = "username"
    HOSTNAME = "hostname"


class RunTrigger(StrEnum):
    SCHEDULER = "scheduler"
    N8N = "n8n"
    MANUAL = "manual"


class RunStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class AuditResult(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"
    DENIED = "denied"


class NotificationChannel(StrEnum):
    IN_APP = "in_app"
    SLACK = "slack"
    EMAIL = "email"


class NotificationStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    SIMULATED = "simulated"


class ServiceStatus(StrEnum):
    UP = "up"
    DOWN = "down"
    DEGRADED = "degraded"
    NOT_CONFIGURED = "not_configured"
    SIMULATED = "simulated"


class IocType(StrEnum):
    IP = "ip"
    DOMAIN = "domain"
    HASH = "hash"
    USERNAME = "username"


class IncidentActionType(StrEnum):
    INVESTIGATION = "investigation"
    CONTAINMENT = "containment"
    ERADICATION = "eradication"
    RESOLUTION = "resolution"
    NOTE = "note"


class AiProvider(StrEnum):
    OLLAMA = "ollama"
    DETERMINISTIC = "deterministic"


class AiStatus(StrEnum):
    SUCCESS = "success"
    FALLBACK = "fallback"
    FAILED = "failed"


class EventType(StrEnum):
    AUTH_SUCCESS = "auth_success"
    AUTH_FAILURE = "auth_failure"
    ACCOUNT_LOCKED = "account_locked"
    PRIVILEGE_CHANGE = "privilege_change"
    GROUP_MEMBERSHIP_CHANGE = "group_membership_change"
    PASSWORD_CHANGE = "password_change"
    VPN_CONNECT = "vpn_connect"
    VPN_DISCONNECT = "vpn_disconnect"
    VPN_AUTH_FAILURE = "vpn_auth_failure"
    MALWARE_DETECTED = "malware_detected"
    SUSPICIOUS_PROCESS = "suspicious_process"
    EDR_QUARANTINE = "edr_quarantine"
    CONNECTION_ALLOWED = "connection_allowed"
    CONNECTION_BLOCKED = "connection_blocked"
    PORT_SCAN = "port_scan"
    IDS_ALERT = "ids_alert"
    OTHER = "other"


EVENT_TYPES: frozenset[str] = frozenset(e.value for e in EventType)
SOURCE_TYPES: frozenset[str] = frozenset(e.value for e in SourceType)
SEVERITIES: tuple[str, ...] = tuple(e.value for e in Severity)
