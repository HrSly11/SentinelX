"""Deterministic analysis built only from event data (used when the LLM is unavailable or invalid)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.services.correlation.evaluator import KEY_LABELS, SOURCE_LABELS

EVENT_LABELS = {
    "auth_success": "inicios de sesión exitosos", "auth_failure": "inicios de sesión fallidos",
    "account_locked": "bloqueos de cuenta", "privilege_change": "asignaciones de privilegios",
    "group_membership_change": "cambios de pertenencia a grupos", "password_change": "cambios de contraseña",
    "vpn_connect": "conexiones VPN", "vpn_disconnect": "desconexiones VPN",
    "vpn_auth_failure": "fallos de autenticación VPN", "malware_detected": "detecciones de malware",
    "suspicious_process": "procesos sospechosos", "edr_quarantine": "cuarentenas EDR",
    "connection_allowed": "conexiones permitidas", "connection_blocked": "conexiones bloqueadas",
    "port_scan": "escaneos de puertos", "ids_alert": "alertas IDS", "other": "otros eventos",
}

MITRE: dict[str, tuple[str, str]] = {
    "auth_failure": ("T1110", "Brute Force"),
    "account_locked": ("T1110", "Brute Force"),
    "vpn_auth_failure": ("T1110", "Brute Force"),
    "vpn_connect": ("T1133", "External Remote Services"),
    "port_scan": ("T1046", "Network Service Discovery"),
    "malware_detected": ("T1204", "User Execution"),
    "suspicious_process": ("T1059", "Command and Scripting Interpreter"),
    "privilege_change": ("T1098", "Account Manipulation"),
    "group_membership_change": ("T1098", "Account Manipulation"),
}

RECOMMENDATIONS: dict[str, str] = {
    "auth_failure": "Verificar con el titular si reconoce los intentos de autenticación y forzar el cambio de contraseña si no los reconoce.",
    "vpn_connect": "Revisar la sesión VPN activa (origen, dispositivo y horario) y terminarla si no es legítima.",
    "vpn_auth_failure": "Evaluar el bloqueo temporal de la IP de origen en el concentrador VPN.",
    "port_scan": "Analizar la IP de origen del escaneo y evaluar su bloqueo perimetral.",
    "malware_detected": "Aislar el equipo afectado desde la consola EDR y recolectar evidencia forense.",
    "suspicious_process": "Revisar el árbol de procesos y la línea de comandos del proceso sospechoso.",
    "privilege_change": "Validar con el área responsable la legitimidad del cambio de privilegios y revertirlo si no está autorizado.",
    "group_membership_change": "Revisar los cambios de membresía en grupos privilegiados de Active Directory.",
    "account_locked": "Confirmar la causa del bloqueo de cuenta con el usuario afectado.",
}


def build(rule_name: str | None, key_type: str, key_value: str, severity: str, risk_score: int,
          events: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the analysis dictionary (same shape as the validated LLM output)."""
    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in events:
        by_source[e["source_type"]].append(e)
    entity = f"{KEY_LABELS.get(key_type, 'la entidad')} {key_value}"

    facts = []
    for source_type, items in sorted(by_source.items()):
        counts: dict[str, int] = defaultdict(int)
        for e in items:
            counts[e["event_type"]] += 1
        detail = ", ".join(f"{n} {EVENT_LABELS.get(t, t)}" for t, n in sorted(counts.items()))
        facts.append({"statement": f"{SOURCE_LABELS.get(source_type, source_type)} registró {detail} asociados a "
                                   f"{entity}.", "event_ids": [e["id"] for e in items]})

    types = {e["event_type"] for e in events}
    inferences = []
    if types & {"auth_failure", "vpn_auth_failure", "account_locked"} and types & {"vpn_connect", "auth_success"}:
        inferences.append({"statement": "Los intentos fallidos seguidos de un acceso exitoso son consistentes con "
                                        "credenciales comprometidas.", "confidence": "medium"})
    if "port_scan" in types and types & {"vpn_connect", "vpn_auth_failure", "auth_failure"}:
        inferences.append({"statement": "La actividad de reconocimiento previa al intento de acceso sugiere un "
                                        "ataque dirigido desde el mismo origen.", "confidence": "medium"})
    if types & {"malware_detected", "suspicious_process"} and types & {"privilege_change", "group_membership_change"}:
        inferences.append({"statement": "La detección en el endpoint junto con cambios de privilegios sugiere "
                                        "escalamiento de privilegios desde un equipo comprometido.",
                           "confidence": "high"})
    if len(by_source) >= 3:
        inferences.append({"statement": f"La coincidencia de {len(by_source)} fuentes independientes sobre "
                                        f"{entity} indica una posible campaña multi-etapa.", "confidence": "medium"})
    if not inferences:
        inferences.append({"statement": "La coincidencia temporal entre fuentes distintas requiere validación "
                                        "manual para descartar actividad legítima.", "confidence": "low"})

    patterns: dict[str, dict[str, Any]] = {}
    for e in events:
        if e["event_type"] in MITRE:
            tid, name = MITRE[e["event_type"]]
            patterns.setdefault(tid, {"technique_id": tid, "name": name, "evidence_event_ids": []})
            patterns[tid]["evidence_event_ids"].append(e["id"])
    if "vpn_connect" in types and types & {"auth_failure", "vpn_auth_failure"}:
        ids = [e["id"] for e in events if e["event_type"] in ("vpn_connect", "auth_success")]
        patterns.setdefault("T1078", {"technique_id": "T1078", "name": "Valid Accounts", "evidence_event_ids": ids})

    recs = [RECOMMENDATIONS[t] for t in sorted(types) if t in RECOMMENDATIONS]
    recs.append("Documentar las acciones de investigación en la alerta y escalar a incidente si se confirma.")

    sources_txt = ", ".join(SOURCE_LABELS.get(s, s) for s in sorted(by_source))
    narrative = (f"La regla «{rule_name or 'correlación'}» relacionó {len(events)} eventos de {len(by_source)} "
                 f"fuentes ({sources_txt}) asociados a {entity}. "
                 + " ".join(f["statement"] for f in facts) + " "
                 + inferences[0]["statement"]
                 + f" El puntaje de riesgo determinista es {risk_score}/100 (severidad {severity}). "
                 "Este análisis fue generado de forma determinista a partir de los datos, sin intervención del LLM.")
    return {"observed_facts": facts, "inferences": inferences, "attack_patterns": list(patterns.values()),
            "risk_classification": severity, "recommendations": recs[:8], "narrative": narrative}
