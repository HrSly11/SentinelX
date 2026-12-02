"""RBAC catalogue: permissions and the default role matrix (contract section 5)."""

from __future__ import annotations

PERMISSIONS: dict[str, str] = {
    "dashboard:read": "Consultar el dashboard",
    "events:read": "Consultar eventos de seguridad",
    "events:write": "Registrar y simular eventos",
    "sources:read": "Consultar fuentes",
    "sources:write": "Administrar fuentes y claves de ingesta",
    "correlations:read": "Consultar correlaciones",
    "correlations:write": "Ejecutar y revisar correlaciones",
    "rules:read": "Consultar reglas de correlación",
    "rules:write": "Administrar reglas de correlación",
    "alerts:read": "Consultar alertas",
    "alerts:write": "Gestionar alertas",
    "incidents:read": "Consultar incidentes",
    "incidents:write": "Gestionar incidentes",
    "ai:read": "Consultar análisis de IA",
    "ai:write": "Ejecutar análisis de IA",
    "reports:read": "Consultar reportes",
    "reports:generate": "Generar reportes",
    "users:read": "Consultar usuarios",
    "users:write": "Administrar usuarios",
    "roles:read": "Consultar roles y permisos",
    "roles:write": "Administrar roles y permisos",
    "audit:read": "Consultar la bitácora",
    "config:read": "Consultar la configuración",
    "config:write": "Modificar la configuración",
    "iocs:read": "Consultar indicadores de compromiso",
    "iocs:write": "Administrar indicadores de compromiso",
    "notifications:read": "Consultar notificaciones",
    "notifications:write": "Administrar notificaciones",
    "health:read": "Consultar el estado de los servicios",
    "sessions:manage": "Administrar sesiones activas",
}


def _expand(*patterns: str) -> list[str]:
    """Expand ``module:*`` wildcards against the catalogue."""
    result: list[str] = []
    for pattern in patterns:
        if pattern.endswith(":*"):
            prefix = pattern[:-1]
            result.extend(code for code in PERMISSIONS if code.startswith(prefix))
        else:
            result.append(pattern)
    return sorted(set(result))


ROLES: dict[str, dict[str, object]] = {
    "admin": {
        "display_name": "Administrador",
        "description": "Acceso completo a la plataforma.",
        "permissions": sorted(PERMISSIONS),
    },
    "soc_analyst": {
        "display_name": "Analista SOC",
        "description": "Monitorea eventos, investiga correlaciones y gestiona alertas e incidentes.",
        "permissions": _expand(
            "dashboard:read", "events:*", "sources:read", "correlations:*", "rules:read",
            "alerts:*", "incidents:*", "ai:*", "iocs:*", "reports:read",
            "notifications:read", "health:read",
        ),
    },
    "supervisor": {
        "display_name": "Supervisor",
        "description": "Supervisa la operación y genera reportes gerenciales.",
        "permissions": _expand(
            "dashboard:read", "reports:*", "events:read", "sources:read", "correlations:read",
            "rules:read", "alerts:read", "incidents:read", "ai:read", "iocs:read",
            "notifications:read", "health:read", "users:read",
        ),
    },
    "auditor": {
        "display_name": "Auditor",
        "description": "Revisa la bitácora y la trazabilidad de la operación.",
        "permissions": _expand(
            "audit:read", "dashboard:read", "events:read", "sources:read", "correlations:read",
            "rules:read", "alerts:read", "incidents:read", "ai:read", "iocs:read",
            "reports:read", "notifications:read",
        ),
    },
}


def permission_module(code: str) -> str:
    """Return the module part of a ``module:action`` permission code."""
    return code.split(":", 1)[0]
