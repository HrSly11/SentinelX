"""ORM models. Importing this package registers every table on ``Base.metadata``."""

from app.models.ai import AiAnalysis
from app.models.audit import AuditLog, UserModuleSession
from app.models.case import Alert, AlertHistory, Incident, IncidentHistory, incident_alerts
from app.models.correlation import CorrelationRule, CorrelationRun, EventCorrelation, correlation_events
from app.models.event import SecurityEvent, Source
from app.models.platform import GeneratedReport, Ioc, Notification, SystemConfiguration
from app.models.user import PasswordResetToken, Permission, Role, User, UserSession, role_permissions, user_roles

__all__ = [
    "AiAnalysis", "Alert", "AlertHistory", "AuditLog", "CorrelationRule", "CorrelationRun", "EventCorrelation",
    "GeneratedReport", "Incident", "IncidentHistory", "Ioc", "Notification", "PasswordResetToken", "Permission",
    "Role", "SecurityEvent", "Source", "SystemConfiguration", "User", "UserModuleSession", "UserSession",
    "correlation_events", "incident_alerts", "role_permissions", "user_roles",
]
