"""Runtime configuration stored in ``system_configurations`` with typed defaults."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import SEVERITIES
from app.core.exceptions import NotFoundError, ValidationAppError
from app.models import SystemConfiguration

SECRET_MASK = "••••••"


@dataclass(frozen=True)
class ConfigSpec:
    """Definition of a configuration key."""

    default: Any
    category: str
    description: str
    kind: str  # bool | int | float | str | severity | list
    min_value: float | None = None
    max_value: float | None = None
    is_secret: bool = False


CONFIG_SPECS: dict[str, ConfigSpec] = {
    "correlation.window_minutes": ConfigSpec(15, "correlation", "Ventana temporal de correlación (minutos)", "int", 1, 10080),
    "correlation.interval_minutes": ConfigSpec(15, "correlation", "Intervalo del planificador interno (minutos)", "int", 1, 1440),
    "correlation.internal_scheduler_enabled": ConfigSpec(
        True, "correlation", "Ejecutar el motor con el planificador interno (desactivar si n8n orquesta)", "bool"),
    "correlation.min_alert_severity": ConfigSpec("medium", "correlation", "Severidad mínima para generar alertas", "severity"),
    "correlation.allowlist_ips": ConfigSpec([], "correlation", "IP excluidas de la correlación", "list"),
    "correlation.allowlist_users": ConfigSpec([], "correlation", "Usuarios excluidos de la correlación", "list"),
    "ai.enabled": ConfigSpec(True, "ai", "Habilitar el análisis con LLM (Ollama)", "bool"),
    "ai.model": ConfigSpec("qwen2.5:3b", "ai", "Modelo de Ollama utilizado por LangChain", "str"),
    "ai.temperature": ConfigSpec(0.1, "ai", "Temperatura del modelo", "float", 0, 2),
    "ai.timeout_seconds": ConfigSpec(120, "ai", "Tiempo máximo de respuesta del LLM (segundos)", "int", 5, 900),
    "ai.max_events_per_prompt": ConfigSpec(40, "ai", "Máximo de eventos enviados al LLM por correlación", "int", 1, 200),
    "notifications.slack_enabled": ConfigSpec(True, "notifications", "Enviar notificaciones a Slack", "bool"),
    "notifications.slack_min_severity": ConfigSpec("high", "notifications", "Severidad mínima para notificar en Slack", "severity"),
    "platform.name": ConfigSpec("SentinelX", "platform", "Nombre de la plataforma", "str"),
    "platform.organization": ConfigSpec("Organización Demo", "platform", "Nombre de la organización", "str"),
    "security.max_failed_logins": ConfigSpec(5, "security", "Intentos fallidos antes de bloquear la cuenta", "int", 1, 50),
    "security.lockout_minutes": ConfigSpec(15, "security", "Minutos de bloqueo tras exceder los intentos", "int", 1, 1440),
}


def validate_value(key: str, value: Any) -> Any:
    """Coerce and validate a value for ``key``; raises ValidationAppError."""
    spec = CONFIG_SPECS.get(key)
    if spec is None:
        raise NotFoundError("Clave de configuración desconocida")
    try:
        if spec.kind == "bool":
            if not isinstance(value, bool):
                raise ValueError("Se esperaba verdadero o falso")
            return value
        if spec.kind in ("int", "float"):
            if isinstance(value, bool):
                raise ValueError("Se esperaba un número")
            number: float = int(value) if spec.kind == "int" else float(value)
            if spec.kind == "int" and float(value) != int(value):
                raise ValueError("Se esperaba un número entero")
            if spec.min_value is not None and number < spec.min_value:
                raise ValueError(f"El valor mínimo es {spec.min_value:g}")
            if spec.max_value is not None and number > spec.max_value:
                raise ValueError(f"El valor máximo es {spec.max_value:g}")
            return number
        if spec.kind == "severity":
            if value not in SEVERITIES:
                raise ValueError("Severidad inválida")
            return value
        if spec.kind == "list":
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ValueError("Se esperaba una lista de textos")
            return [v.strip() for v in value if v.strip()]
        if not isinstance(value, str) or not value.strip() or len(value) > 255:
            raise ValueError("Se esperaba un texto de 1 a 255 caracteres")
        return value.strip()
    except (TypeError, ValueError) as exc:
        raise ValidationAppError(f"Valor inválido para {key}: {exc}") from exc


def ensure_defaults(db: Session) -> None:
    """Insert missing configuration keys with their defaults (idempotent)."""
    existing = set(db.execute(select(SystemConfiguration.key)).scalars())
    for key, spec in CONFIG_SPECS.items():
        if key not in existing:
            db.add(SystemConfiguration(key=key, value=spec.default, category=spec.category,
                                       description=spec.description, is_secret=spec.is_secret))
    db.flush()


def get_value(db: Session, key: str) -> Any:
    """Return the stored value of ``key`` or its default."""
    row = db.get(SystemConfiguration, key)
    if row is None:
        spec = CONFIG_SPECS.get(key)
        return spec.default if spec else None
    return row.value


def list_items(db: Session) -> list[SystemConfiguration]:
    """All configuration rows ordered by category and key."""
    ensure_defaults(db)
    return list(db.execute(select(SystemConfiguration).order_by(SystemConfiguration.category,
                                                                SystemConfiguration.key)).scalars())


def set_value(db: Session, key: str, value: Any, user_id: int | None) -> tuple[SystemConfiguration, Any]:
    """Validate and persist ``value``. Returns ``(row, old_value)``."""
    spec = CONFIG_SPECS.get(key)
    if spec is not None and spec.is_secret and value == SECRET_MASK:
        raise ValidationAppError(f"Valor inválido para {key}: no se puede guardar la máscara de secreto")
    clean = validate_value(key, value)
    ensure_defaults(db)
    row = db.get(SystemConfiguration, key)
    assert row is not None
    old = row.value
    row.value = clean
    row.updated_by_id = user_id
    db.flush()
    db.refresh(row)
    return row, old
