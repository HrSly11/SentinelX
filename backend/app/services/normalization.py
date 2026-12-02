"""Per-source normalizers that map heterogeneous raw events to the unified event model.

Raw payloads are untrusted: every field is type-checked, truncated and stripped of control
characters before being stored. Unknown fields are preserved only inside ``raw``.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.enums import EVENT_TYPES, SEVERITIES

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

DEFAULT_SEVERITY: dict[str, str] = {
    "auth_success": "info", "auth_failure": "low", "account_locked": "medium", "privilege_change": "high",
    "group_membership_change": "high", "password_change": "low", "vpn_connect": "info", "vpn_disconnect": "info",
    "vpn_auth_failure": "low", "malware_detected": "high", "suspicious_process": "medium",
    "edr_quarantine": "medium", "connection_allowed": "info", "connection_blocked": "low", "port_scan": "medium",
    "ids_alert": "medium", "other": "info",
}
CATEGORY: dict[str, str] = {
    "auth_success": "authentication", "auth_failure": "authentication", "account_locked": "authentication",
    "password_change": "identity", "privilege_change": "identity", "group_membership_change": "identity",
    "vpn_connect": "remote_access", "vpn_disconnect": "remote_access", "vpn_auth_failure": "remote_access",
    "malware_detected": "endpoint", "suspicious_process": "endpoint", "edr_quarantine": "endpoint",
    "connection_allowed": "network", "connection_blocked": "network", "port_scan": "network",
    "ids_alert": "network", "other": "other",
}
AD_EVENT_IDS: dict[int, str] = {
    4624: "auth_success", 4625: "auth_failure", 4740: "account_locked", 4728: "group_membership_change",
    4732: "group_membership_change", 4672: "privilege_change", 4723: "password_change", 4724: "password_change",
}


class NormalizationError(ValueError):
    """Raised when a raw event cannot be normalized."""


@dataclass
class NormalizedEvent:
    """Unified representation of a security event."""

    event_type: str
    category: str
    severity: str
    occurred_at: datetime
    message: str
    src_ip: str | None = None
    dst_ip: str | None = None
    src_port: int | None = None
    dst_port: int | None = None
    username: str | None = None
    hostname: str | None = None
    country: str | None = None
    action: str | None = None
    outcome: str | None = None
    external_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["occurred_at"] = self.occurred_at.isoformat()
        return data


# --- Field helpers --------------------------------------------------------------------------
def clean_text(value: Any, max_len: int = 255) -> str | None:
    """Coerce to a trimmed string without control characters, or None."""
    if value is None or isinstance(value, (dict, list)):
        return None
    text = _CONTROL_CHARS.sub("", str(value)).strip()
    return text[:max_len] or None


def normalize_username(value: Any) -> str | None:
    """Lower-case and strip the domain (``CORP\\jdoe`` / ``jdoe@corp.local`` -> ``jdoe``)."""
    text = clean_text(value, 255)
    if not text:
        return None
    text = text.lower()
    if "\\" in text:
        text = text.rsplit("\\", 1)[1]
    if "@" in text:
        text = text.split("@", 1)[0]
    text = text.strip()
    return text[:128] or None


def normalize_ip(value: Any) -> str | None:
    """Return a valid IPv4/IPv6 address string or None."""
    text = clean_text(value, 64)
    if not text:
        return None
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        return None


def normalize_port(value: Any) -> int | None:
    """Return a TCP/UDP port number in range or None."""
    try:
        port = int(value)
    except (TypeError, ValueError):
        return None
    return port if 0 <= port <= 65535 else None


def parse_timestamp(value: Any, now: datetime) -> datetime:
    """Parse ISO-8601 or epoch seconds/milliseconds. Missing -> ``now``; future values are capped."""
    if value is None or value == "":
        return now
    parsed: datetime
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = value / 1000 if value > 1e11 else value
        parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
    elif isinstance(value, str):
        text = value.strip().replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as exc:
            raise NormalizationError(f"Marca de tiempo inválida: {value[:40]}") from exc
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        raise NormalizationError("Marca de tiempo inválida")
    parsed = parsed.astimezone(timezone.utc)
    if parsed > now + timedelta(minutes=5):
        return now
    return parsed


def _severity(raw: dict[str, Any], event_type: str) -> str:
    value = clean_text(raw.get("severity"), 16)
    if value and value.lower() in SEVERITIES:
        return value.lower()
    return DEFAULT_SEVERITY.get(event_type, "info")


def _build(raw: dict[str, Any], now: datetime, event_type: str, message: str, **fields: Any) -> NormalizedEvent:
    return NormalizedEvent(
        event_type=event_type, category=CATEGORY.get(event_type, "other"), severity=_severity(raw, event_type),
        occurred_at=parse_timestamp(raw.get("timestamp") or raw.get("occurred_at"), now),
        message=(clean_text(message, 2000) or event_type),
        external_id=clean_text(raw.get("id") or raw.get("event_uid") or raw.get("external_id"), 255), **fields,
    )


# --- Source normalizers ---------------------------------------------------------------------
def normalize_vpn(raw: dict[str, Any], now: datetime) -> NormalizedEvent:
    action = (clean_text(raw.get("action"), 32) or "").lower()
    mapping = {"connect": "vpn_connect", "disconnect": "vpn_disconnect", "auth_failed": "vpn_auth_failure"}
    if action not in mapping:
        raise NormalizationError("Acción VPN desconocida (connect, disconnect, auth_failed)")
    event_type = mapping[action]
    user = normalize_username(raw.get("user"))
    ip = normalize_ip(raw.get("client_ip"))
    country = clean_text(raw.get("country"), 64)
    verb = {"vpn_connect": "conexión VPN establecida", "vpn_disconnect": "desconexión VPN",
            "vpn_auth_failure": "fallo de autenticación VPN"}[event_type]
    msg = f"{verb.capitalize()} para {user or 'usuario desconocido'} desde {ip or 'IP desconocida'}"
    if country:
        msg += f" ({country})"
    return _build(raw, now, event_type, msg, src_ip=ip, dst_ip=normalize_ip(raw.get("assigned_ip")),
                  username=user, hostname=clean_text(raw.get("device")), country=country, action=action,
                  outcome="failure" if event_type == "vpn_auth_failure" else "success")


def normalize_edr(raw: dict[str, Any], now: datetime) -> NormalizedEvent:
    detection = (clean_text(raw.get("detection"), 32) or "").lower()
    mapping = {"malware": "malware_detected", "suspicious_process": "suspicious_process", "quarantine": "edr_quarantine"}
    if detection not in mapping:
        raise NormalizationError("Detección EDR desconocida (malware, suspicious_process, quarantine)")
    event_type = mapping[detection]
    host = clean_text(raw.get("hostname"))
    if not host:
        raise NormalizationError("El evento EDR requiere hostname")
    threat = clean_text(raw.get("threat_name"), 200)
    process = clean_text(raw.get("process"), 200)
    detail = threat or process or detection
    msg = f"EDR: {detail} en {host}"
    return _build(raw, now, event_type, msg, src_ip=normalize_ip(raw.get("local_ip")), hostname=host,
                  username=normalize_username(raw.get("user")), action=detection,
                  outcome="quarantined" if event_type == "edr_quarantine" else "detected")


def normalize_firewall(raw: dict[str, Any], now: datetime) -> NormalizedEvent:
    action = (clean_text(raw.get("action"), 16) or "").lower()
    if action not in ("allow", "deny", "drop"):
        raise NormalizationError("Acción de firewall desconocida (allow, deny, drop)")
    src = normalize_ip(raw.get("src_ip"))
    if not src:
        raise NormalizationError("El evento de firewall requiere src_ip válida")
    signature = (clean_text(raw.get("signature"), 200) or "")
    sig_lower = signature.lower()
    if "scan" in sig_lower:
        event_type = "port_scan"
    elif re.search(r"\bids\b", sig_lower):
        event_type = "ids_alert"
    else:
        event_type = "connection_allowed" if action == "allow" else "connection_blocked"
    dst = normalize_ip(raw.get("dst_ip"))
    dport = normalize_port(raw.get("dst_port"))
    msg = f"Firewall {action}: {src} -> {dst or '?'}" + (f":{dport}" if dport is not None else "")
    if signature:
        msg += f" [{signature}]"
    return _build(raw, now, event_type, msg, src_ip=src, dst_ip=dst, src_port=normalize_port(raw.get("src_port")),
                  dst_port=dport, action=action, outcome="allowed" if action == "allow" else "blocked")


def normalize_active_directory(raw: dict[str, Any], now: datetime) -> NormalizedEvent:
    try:
        event_id = int(raw.get("event_id"))  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise NormalizationError("El evento de Active Directory requiere event_id numérico") from exc
    event_type = AD_EVENT_IDS.get(event_id, "other")
    user = normalize_username(raw.get("target_user"))
    ip = normalize_ip(raw.get("source_ip"))
    labels = {
        "auth_success": "Inicio de sesión exitoso", "auth_failure": "Inicio de sesión fallido",
        "account_locked": "Cuenta bloqueada", "group_membership_change": "Cambio de pertenencia a grupo",
        "privilege_change": "Asignación de privilegios especiales", "password_change": "Cambio de contraseña",
        "other": "Evento de directorio",
    }
    msg = f"AD {event_id}: {labels[event_type]} de {user or 'usuario desconocido'}"
    if ip:
        msg += f" desde {ip}"
    group = clean_text(raw.get("group"), 128)
    if group:
        msg += f" (grupo {group})"
    outcome = "failure" if event_type in ("auth_failure", "account_locked") else "success"
    return _build(raw, now, event_type, msg, src_ip=ip, username=user, hostname=clean_text(raw.get("workstation")),
                  action=str(event_id), outcome=outcome)


def normalize_generic(raw: dict[str, Any], now: datetime) -> NormalizedEvent:
    event_type = (clean_text(raw.get("event_type"), 48) or "other").lower()
    if event_type not in EVENT_TYPES:
        event_type = "other"
    return _build(raw, now, event_type, clean_text(raw.get("message"), 2000) or event_type,
                  src_ip=normalize_ip(raw.get("src_ip")), dst_ip=normalize_ip(raw.get("dst_ip")),
                  src_port=normalize_port(raw.get("src_port")), dst_port=normalize_port(raw.get("dst_port")),
                  username=normalize_username(raw.get("username")), hostname=clean_text(raw.get("hostname")),
                  country=clean_text(raw.get("country"), 64), action=clean_text(raw.get("action"), 64),
                  outcome=clean_text(raw.get("outcome"), 64))


NORMALIZERS: dict[str, Callable[[dict[str, Any], datetime], NormalizedEvent]] = {
    "vpn": normalize_vpn,
    "edr": normalize_edr,
    "firewall": normalize_firewall,
    "active_directory": normalize_active_directory,
    "other": normalize_generic,
}


def normalize(source_type: str, raw: dict[str, Any], now: datetime) -> NormalizedEvent:
    """Normalize ``raw`` according to the source type (pre-normalized payloads are accepted as-is)."""
    if not isinstance(raw, dict):
        raise NormalizationError("Cada evento debe ser un objeto JSON")
    if "event_type" in raw and raw.get("event_type") in EVENT_TYPES:
        return normalize_generic(raw, now)
    return NORMALIZERS.get(source_type, normalize_generic)(raw, now)
