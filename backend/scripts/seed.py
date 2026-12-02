"""Idempotent database seed: RBAC, demo users, sources, correlation rules, config, IoCs and DEMO telemetry."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.core.enums import CaseStatus, IncidentActionType, Severity  # noqa: E402
from app.core.permissions import PERMISSIONS, ROLES, permission_module  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import Alert, CorrelationRule, Ioc, Permission, Role, SecurityEvent, User  # noqa: E402
from app.schemas.cases import AlertToIncident, AlertUpdate, IncidentActionRequest  # noqa: E402
from app.services import audit, case_service, config_service, ingestion_service, simulator  # noqa: E402
from app.services.audit import SYSTEM_ACTOR, Actor  # noqa: E402
from app.services.correlation import engine as correlation_engine  # noqa: E402

DEFAULT_RULES: list[dict[str, Any]] = [
    {
        "name": "Compromiso de credenciales vía VPN",
        "description": "Detecta múltiples inicios de sesión fallidos en Active Directory seguidos de una conexión VPN exitosa del mismo usuario.",
        "group_by": "username",
        "window_minutes": 15,
        "min_source_types": 2,
        "required_source_types": ["active_directory", "vpn"],
        "conditions": [
            {"source_type": "active_directory", "event_types": ["auth_failure"], "min_count": 3},
            {"source_type": "vpn", "event_types": ["vpn_connect"], "min_count": 1},
        ],
        "min_events": 4,
        "base_severity": "high",
        "base_score": 55,
        "suppression_minutes": 60,
    },
    {
        "name": "Reconocimiento seguido de acceso remoto",
        "description": "Correlaciona escaneos de puertos o bloqueos perimetrales con intentos de acceso VPN desde la misma dirección IP.",
        "group_by": "src_ip",
        "window_minutes": 15,
        "min_source_types": 2,
        "required_source_types": ["firewall", "vpn"],
        "conditions": [
            {"source_type": "firewall", "event_types": ["port_scan", "connection_blocked"], "min_count": 1},
            {"source_type": "vpn", "event_types": ["vpn_auth_failure", "vpn_connect"], "min_count": 1},
        ],
        "min_events": 2,
        "base_severity": "medium",
        "base_score": 45,
        "suppression_minutes": 60,
    },
    {
        "name": "Endpoint comprometido con escalamiento de privilegios",
        "description": "Detecta actividad maliciosa en EDR combinada con asignaciones de privilegios o cambios de grupos en Active Directory.",
        "group_by": "username",
        "window_minutes": 15,
        "min_source_types": 2,
        "required_source_types": ["edr", "active_directory"],
        "conditions": [
            {"source_type": "edr", "event_types": ["malware_detected", "suspicious_process"], "min_count": 1},
            {
                "source_type": "active_directory",
                "event_types": ["privilege_change", "group_membership_change"],
                "min_count": 1,
            },
        ],
        "min_events": 2,
        "base_severity": "critical",
        "base_score": 70,
        "suppression_minutes": 60,
    },
    {
        "name": "Campaña multi-etapa",
        "description": "Identifica actividad simultánea de al menos tres tipos de fuentes independientes asociada a una misma cuenta de usuario.",
        "group_by": "username",
        "window_minutes": 15,
        "min_source_types": 3,
        "required_source_types": [],
        "conditions": [],
        "min_events": 4,
        "base_severity": "critical",
        "base_score": 65,
        "suppression_minutes": 60,
    },
    {
        "name": "Campaña multi-etapa por IP",
        "description": "Identifica actividad simultánea de al menos tres tipos de fuentes independientes originada desde una misma IP.",
        "group_by": "src_ip",
        "window_minutes": 15,
        "min_source_types": 3,
        "required_source_types": [],
        "conditions": [],
        "min_events": 4,
        "base_severity": "critical",
        "base_score": 65,
        "suppression_minutes": 60,
    },
]

DEFAULT_IOCS: list[dict[str, Any]] = [
    {
        "ioc_type": "ip",
        "value": "185.220.101.42",
        "description": "Nodo de salida Tor asociado a campañas de fuerza bruta y acceso remoto no autorizado.",
        "severity": "critical",
        "source": "ThreatIntel-Demo",
    },
    {
        "ioc_type": "ip",
        "value": "45.155.205.99",
        "description": "Dirección IP reportada por reconocimiento activo de servicios expuestos.",
        "severity": "high",
        "source": "CERT-Demo",
    },
    {
        "ioc_type": "ip",
        "value": "91.214.124.88",
        "description": "Infraestructura asociada a ataques de diccionario contra concentradores VPN.",
        "severity": "high",
        "source": "AbuseIPDB-Demo",
    },
    {
        "ioc_type": "domain",
        "value": "c2-update-service.evil-demo.example",
        "description": "Dominio malicioso de comando y control (indicador de demostración).",
        "severity": "critical",
        "source": "ThreatIntel-Demo",
    },
    {
        "ioc_type": "hash",
        "value": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "description": "Hash SHA-256 de herramienta de extracción de credenciales (indicador de demostración).",
        "severity": "high",
        "source": "EDR-Feed-Demo",
    },
]


def seed_rbac_and_users(db: Session) -> dict[str, User]:
    """Ensure permissions, system roles and the 4 demo users exist."""
    settings = get_settings()

    existing_perms = {p.code: p for p in db.execute(select(Permission)).scalars()}
    for code, desc in PERMISSIONS.items():
        if code not in existing_perms:
            perm = Permission(code=code, module=permission_module(code), description=desc)
            db.add(perm)
            existing_perms[code] = perm
        else:
            existing_perms[code].description = desc
    db.flush()

    existing_roles = {r.name: r for r in db.execute(select(Role)).scalars()}
    for rname, spec in ROLES.items():
        wanted_perms = [existing_perms[c] for c in spec["permissions"]]  # type: ignore[index]
        if rname not in existing_roles:
            role = Role(
                name=rname,
                display_name=str(spec["display_name"]),
                description=str(spec["description"]),
                is_system=True,
                permissions=wanted_perms,
            )
            db.add(role)
            existing_roles[rname] = role
        else:
            role = existing_roles[rname]
            role.is_system = True
            role.display_name = str(spec["display_name"])
            role.permissions = wanted_perms
    db.flush()

    demo_users_spec = [
        ("admin", "admin@sentinelx.local", "Administrador SOC", settings.seed_admin_password, "admin"),
        ("analista", "analista@sentinelx.local", "Analista SOC", settings.seed_analyst_password, "soc_analyst"),
        ("supervisor", "supervisor@sentinelx.local", "Supervisor SOC", settings.seed_supervisor_password, "supervisor"),
        ("auditor", "auditor@sentinelx.local", "Auditor de Seguridad", settings.seed_auditor_password, "auditor"),
    ]
    users_by_name: dict[str, User] = {}
    for uname, email, full_name, raw_pwd, rname in demo_users_spec:
        user = db.execute(select(User).where(func.lower(User.username) == uname.lower())).scalar_one_or_none()
        if user is None:
            user = User(
                username=uname,
                email=email,
                full_name=full_name,
                password_hash=hash_password(raw_pwd),
                is_active=True,
                roles=[existing_roles[rname]],
            )
            db.add(user)
            db.flush()
            audit.record(
                db,
                module="users",
                action="create",
                actor=SYSTEM_ACTOR,
                entity_type="user",
                entity_id=user.id,
                details={"username": uname, "role": rname, "seed": True},
            )
        elif not user.roles:
            user.roles = [existing_roles[rname]]
            db.flush()
        users_by_name[uname] = user

    return users_by_name


def seed_catalogues(db: Session, admin_user: User | None = None) -> None:
    """Seed configuration keys, default telemetry sources, correlation rules and sample IoCs."""
    config_service.ensure_defaults(db)
    simulator.ensure_default_sources(db)

    admin_id = admin_user.id if admin_user else None
    existing_rules = {r.name: r for r in db.execute(select(CorrelationRule)).scalars()}
    for rspec in DEFAULT_RULES:
        if rspec["name"] not in existing_rules:
            db.add(
                CorrelationRule(
                    name=rspec["name"],
                    description=rspec["description"],
                    is_enabled=True,
                    group_by=rspec["group_by"],
                    window_minutes=rspec["window_minutes"],
                    min_source_types=rspec["min_source_types"],
                    required_source_types=rspec["required_source_types"],
                    conditions=rspec["conditions"],
                    min_events=rspec["min_events"],
                    base_severity=rspec["base_severity"],
                    base_score=rspec["base_score"],
                    suppression_minutes=rspec["suppression_minutes"],
                    created_by=admin_id,
                )
            )
    db.flush()

    for ispec in DEFAULT_IOCS:
        exists = db.execute(
            select(Ioc.id).where(Ioc.ioc_type == ispec["ioc_type"], Ioc.value == ispec["value"])
        ).first()
        if not exists:
            db.add(
                Ioc(
                    ioc_type=ispec["ioc_type"],
                    value=ispec["value"],
                    description=ispec["description"],
                    severity=ispec["severity"],
                    source=ispec["source"],
                    is_active=True,
                    created_by_id=admin_id,
                )
            )
    db.flush()


def seed_demo_operations(db: Session, users: dict[str, User]) -> dict[str, int]:
    """Seed realistic DEMO multi-source events, correlations, alerts and an incident if empty."""
    existing_events = int(db.execute(select(func.count(SecurityEvent.id))).scalar_one())
    if existing_events > 0:
        return {"events_seeded": 0, "correlations_created": 0, "alerts_created": 0, "incidents_created": 0}

    admin = users["admin"]
    analyst = users["analista"]
    seed_actor = Actor(user_id=admin.id, username=admin.username, ip_address="127.0.0.1", user_agent="sentinelx-seed")
    analyst_actor = Actor(
        user_id=analyst.id, username=analyst.username, ip_address="127.0.0.1", user_agent="sentinelx-seed"
    )

    total_seeded = 0
    for scenario, mins in (
        ("campaign", 12),
        ("bruteforce_vpn", 9),
        ("recon", 7),
        ("lateral_movement", 5),
        ("noise", 4),
    ):
        res = simulator.simulate(db, scenario, minutes_ago=mins, actor=seed_actor)  # type: ignore[arg-type]
        total_seeded += res.accepted

    # Inject one deterministic duplicate event to showcase deduplication metrics
    sources = simulator.ensure_default_sources(db)
    dup_payload = {
        "timestamp": "2026-11-04T00:00:00Z" if False else None,
        "src_ip": "198.51.100.200",
        "dst_ip": "203.0.113.10",
        "dst_port": 443,
        "action": "deny",
        "external_id": "seed-dup-demo-001",
        "_demo": True,
    }
    from app.core.security import utcnow
    dup_payload["timestamp"] = utcnow().replace(microsecond=0).isoformat()
    ingestion_service.ingest(db, sources["firewall"], [dup_payload, dup_payload], channel="simulator", actor=seed_actor)
    total_seeded += 2

    run = correlation_engine.run_correlation(db, trigger="manual", window_minutes=30, actor=seed_actor)

    top_alert = db.execute(
        select(Alert).order_by(Alert.risk_score.desc(), Alert.id.asc()).limit(1)
    ).scalar_one_or_none()
    incidents_created = 0
    if top_alert is not None:
        case_service.update_alert(
            db,
            top_alert.id,
            AlertUpdate(
                status=CaseStatus.INVESTIGATING,
                assigned_to_id=analyst.id,
                comment="Asignada al analista SOC de turno para contención inicial (datos DEMO).",
            ),
            actor=analyst_actor,
        )
        inc = case_service.escalate_alert_to_incident(
            db,
            top_alert.id,
            AlertToIncident(
                title=f"Incidente DEMO: {top_alert.title[:200]}",
                severity=Severity(top_alert.severity),
                assigned_to_id=analyst.id,
            ),
            actor=analyst_actor,
        )
        case_service.add_incident_action(
            db,
            inc.id,
            IncidentActionRequest(
                action_type=IncidentActionType.CONTAINMENT,
                description="Se solicitó bloqueo preventivo de la IP origen en el firewall perimetral y revisión de sesiones activas (DEMO).",
            ),
            actor=analyst_actor,
        )
        incidents_created = 1

    return {
        "events_seeded": total_seeded,
        "correlations_created": run.correlations_created,
        "alerts_created": run.alerts_created,
        "incidents_created": incidents_created,
    }


def seed_all(db: Session, include_demo: bool | None = None) -> dict[str, Any]:
    """Run all idempotent seed stages inside ``db``."""
    settings = get_settings()
    users = seed_rbac_and_users(db)
    seed_catalogues(db, admin_user=users.get("admin"))
    do_demo = settings.seed_demo_data if include_demo is None else include_demo
    demo_stats = (
        seed_demo_operations(db, users)
        if do_demo
        else {"events_seeded": 0, "correlations_created": 0, "alerts_created": 0, "incidents_created": 0}
    )
    return {"users": list(users.keys()), **demo_stats}


def main() -> int:
    db = SessionLocal()
    try:
        summary = seed_all(db)
        db.commit()
        print(f"[seed] Completado exitosamente: {summary}")
        return 0
    except Exception as exc:
        db.rollback()
        print(f"[seed] Error durante la carga inicial: {exc}", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
