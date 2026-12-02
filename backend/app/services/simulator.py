"""Deterministic DEMO event scenario simulator feeding the real ingestion pipeline."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import generate_token, sha256_hex, utcnow
from app.models import Source
from app.schemas.events import SimulateResult, SimulationScenario
from app.services import audit, ingestion_service
from app.services.audit import Actor

DEFAULT_SOURCES: list[dict[str, Any]] = [
    {
        "name": "VPN Corporativa FortiGate",
        "source_type": "vpn",
        "integration_type": "webhook",
        "vendor": "Fortinet",
        "description": "Concentrador VPN SSL/IPsec de acceso remoto corporativo.",
        "config": {"gateway": "vpn-gw-01.corp.local", "region": "PE-LIM"},
    },
    {
        "name": "EDR CrowdStrike Falcon",
        "source_type": "edr",
        "integration_type": "webhook",
        "vendor": "CrowdStrike",
        "description": "Telemetría y detección en estaciones de trabajo y servidores.",
        "config": {"tenant": "corp-prod", "policy": "prevent-high"},
    },
    {
        "name": "Firewall Perimetral Palo Alto",
        "source_type": "firewall",
        "integration_type": "syslog",
        "vendor": "Palo Alto Networks",
        "description": "Firewall de siguiente generación e inspección IDS perimetral.",
        "config": {"cluster": "pa-ha-perimeter", "zone_ext": "untrust"},
    },
    {
        "name": "Active Directory Corporativo",
        "source_type": "active_directory",
        "integration_type": "api_pull",
        "vendor": "Microsoft",
        "description": "Controladores de dominio Windows Server (eventos de seguridad).",
        "config": {"domain": "corp.local", "dc": "DC01.corp.local"},
    },
]


def ensure_default_sources(db: Session) -> dict[str, Source]:
    """Ensure at least one active ``Source`` exists per core ``source_type``."""
    by_type: dict[str, Source] = {}
    existing = list(db.execute(select(Source).order_by(Source.id.asc())).scalars())
    for src in existing:
        if src.operational_status == "active" and src.source_type not in by_type:
            by_type[src.source_type] = src

    for spec in DEFAULT_SOURCES:
        stype = spec["source_type"]
        if stype in by_type:
            continue
        by_name = db.execute(select(Source).where(Source.name == spec["name"])).scalar_one_or_none()
        if by_name is not None:
            by_name.operational_status = "active"
            by_type[stype] = by_name
            continue
        raw_key = "sx_" + generate_token(32)
        src = Source(
            name=spec["name"],
            source_type=stype,
            integration_type=spec["integration_type"],
            vendor=spec["vendor"],
            description=spec["description"],
            config=spec["config"],
            operational_status="active",
            connection_status="unknown",
            ingest_key_hash=sha256_hex(raw_key),
            ingest_key_prefix=raw_key[:10],
        )
        db.add(src)
        db.flush()
        by_type[stype] = src
    return by_type


def _ts(base: datetime, offset_seconds: int) -> str:
    return (base + timedelta(seconds=offset_seconds)).isoformat()


def _tag_demo(scenario: str, batch_uid: str, index: int, payload: dict[str, Any]) -> dict[str, Any]:
    out = dict(payload)
    out["_demo"] = True
    out["_scenario"] = scenario
    out.setdefault("external_id", f"demo-{scenario}-{batch_uid}-{index:02d}")
    return out


def build_scenario_batches(scenario: SimulationScenario, base_time: datetime) -> list[tuple[str, dict[str, Any]]]:
    """Return ``[(source_type, raw_payload), ...]`` for the chosen DEMO scenario."""
    uid = uuid.uuid4().hex[:8]
    raw_items: list[tuple[str, dict[str, Any]]]

    if scenario == "campaign":
        ip_ext = "185.220.101.42"
        user_raw = "CORP\\mrodriguez"
        host = "WS-FIN-04"
        raw_items = [
            ("firewall", {"timestamp": _ts(base_time, 0), "src_ip": ip_ext, "dst_ip": "203.0.113.10",
                          "src_port": 51822, "dst_port": 443, "protocol": "tcp", "action": "deny",
                          "signature": "ET SCAN Nmap SYN Scan"}),
            ("vpn", {"timestamp": _ts(base_time, 25), "user": "mrodriguez@corp.local", "client_ip": ip_ext,
                     "country": "RU", "action": "auth_failed", "gateway": "vpn-gw-01"}),
            ("active_directory", {"timestamp": _ts(base_time, 45), "event_id": 4625, "target_user": user_raw,
                                  "source_ip": ip_ext, "workstation": host, "domain": "CORP"}),
            ("active_directory", {"timestamp": _ts(base_time, 60), "event_id": 4625, "target_user": user_raw,
                                  "source_ip": ip_ext, "workstation": host, "domain": "CORP"}),
            ("active_directory", {"timestamp": _ts(base_time, 75), "event_id": 4625, "target_user": user_raw,
                                  "source_ip": ip_ext, "workstation": host, "domain": "CORP"}),
            ("vpn", {"timestamp": _ts(base_time, 110), "user": "mrodriguez", "client_ip": ip_ext,
                     "assigned_ip": "10.250.0.45", "country": "RU", "action": "connect", "device": host}),
            ("edr", {"timestamp": _ts(base_time, 160), "hostname": host, "user": user_raw,
                     "local_ip": "10.250.0.45", "detection": "suspicious_process",
                     "process": "powershell.exe -NoP -W Hidden -EncodedCommand SQBFAFgA", "severity": "high"}),
            ("active_directory", {"timestamp": _ts(base_time, 210), "event_id": 4672,
                                  "target_user": "mrodriguez@corp.local", "source_ip": ip_ext,
                                  "workstation": host, "group": "Domain Admins"}),
        ]
    elif scenario == "bruteforce_vpn":
        ip_ext = "91.214.124.88"
        raw_items = [
            ("active_directory", {"timestamp": _ts(base_time, 0), "event_id": 4625, "target_user": "CORP\\jperez",
                                  "source_ip": ip_ext, "workstation": "VPN-RADIUS"}),
            ("active_directory", {"timestamp": _ts(base_time, 15), "event_id": 4625, "target_user": "CORP\\jperez",
                                  "source_ip": ip_ext, "workstation": "VPN-RADIUS"}),
            ("active_directory", {"timestamp": _ts(base_time, 30), "event_id": 4625, "target_user": "jperez@corp.local",
                                  "source_ip": ip_ext, "workstation": "VPN-RADIUS"}),
            ("vpn", {"timestamp": _ts(base_time, 45), "user": "jperez", "client_ip": ip_ext,
                     "country": "NL", "action": "auth_failed", "gateway": "vpn-gw-01"}),
            ("vpn", {"timestamp": _ts(base_time, 95), "user": "CORP\\jperez", "client_ip": ip_ext,
                     "assigned_ip": "10.250.0.88", "country": "NL", "action": "connect", "device": "WIN11-EXT"}),
        ]
    elif scenario == "recon":
        ip_ext = "45.155.205.99"
        raw_items = [
            ("firewall", {"timestamp": _ts(base_time, 0), "src_ip": ip_ext, "dst_ip": "203.0.113.10",
                          "src_port": 44110, "dst_port": 443, "protocol": "tcp", "action": "drop",
                          "signature": "SURICATA TCP Port Scan"}),
            ("firewall", {"timestamp": _ts(base_time, 20), "src_ip": ip_ext, "dst_ip": "203.0.113.10",
                          "src_port": 44111, "dst_port": 22, "protocol": "tcp", "action": "deny",
                          "rule": "Block-SSH-External"}),
            ("vpn", {"timestamp": _ts(base_time, 55), "user": "soporte_remoto", "client_ip": ip_ext,
                     "country": "CN", "action": "auth_failed", "gateway": "vpn-gw-01"}),
            ("vpn", {"timestamp": _ts(base_time, 80), "user": "admin_backup", "client_ip": ip_ext,
                     "country": "CN", "action": "auth_failed", "gateway": "vpn-gw-01"}),
        ]
    elif scenario == "lateral_movement":
        ip_int = "10.20.15.32"
        host = "SRV-APP-02"
        raw_items = [
            ("edr", {"timestamp": _ts(base_time, 0), "hostname": host, "user": "CORP\\clopez",
                     "local_ip": ip_int, "detection": "malware",
                     "threat_name": "CredentialDump.LSASS.MemoryRead", "severity": "critical"}),
            ("edr", {"timestamp": _ts(base_time, 35), "hostname": host, "user": "clopez@corp.local",
                     "local_ip": ip_int, "detection": "suspicious_process",
                     "process": "wmic.exe /node:10.20.15.10 process call create cmd.exe", "severity": "high"}),
            ("active_directory", {"timestamp": _ts(base_time, 70), "event_id": 4728, "target_user": "CORP\\clopez",
                                  "source_ip": ip_int, "workstation": host, "group": "Domain Admins"}),
            ("active_directory", {"timestamp": _ts(base_time, 95), "event_id": 4672, "target_user": "clopez",
                                  "source_ip": ip_int, "workstation": host}),
            ("firewall", {"timestamp": _ts(base_time, 120), "src_ip": ip_int, "dst_ip": "10.20.99.10",
                          "src_port": 59201, "dst_port": 445, "protocol": "tcp", "action": "deny",
                          "rule": "Segment-Restricted-SMB"}),
        ]
    else:  # "noise" — strictly disjoint single-source routine telemetry (must NOT correlate)
        raw_items = [
            ("vpn", {"timestamp": _ts(base_time, 0), "user": "ana.torres", "client_ip": "190.12.34.10",
                     "assigned_ip": "10.250.1.10", "country": "PE", "action": "connect", "device": "LAP-COM-04"}),
            ("vpn", {"timestamp": _ts(base_time, 40), "user": "ana.torres", "client_ip": "190.12.34.10",
                     "country": "PE", "action": "disconnect", "device": "LAP-COM-04"}),
            ("active_directory", {"timestamp": _ts(base_time, 15), "event_id": 4624, "target_user": "luis.gomez",
                                  "source_ip": "10.10.1.21", "workstation": "WS-ADM-01"}),
            ("active_directory", {"timestamp": _ts(base_time, 30), "event_id": 4625, "target_user": "rosa.diaz",
                                  "source_ip": "10.10.1.22", "workstation": "WS-RRHH-03"}),
            ("firewall", {"timestamp": _ts(base_time, 20), "src_ip": "10.10.2.55", "dst_ip": "8.8.8.8",
                          "src_port": 53012, "dst_port": 53, "protocol": "udp", "action": "allow",
                          "rule": "Allow-DNS-Outbound"}),
            ("firewall", {"timestamp": _ts(base_time, 50), "src_ip": "198.51.100.77", "dst_ip": "203.0.113.10",
                          "src_port": 60123, "dst_port": 8080, "protocol": "tcp", "action": "deny",
                          "rule": "Default-External-Deny"}),
            ("edr", {"timestamp": _ts(base_time, 65), "hostname": "WS-MKT-09", "user": "pedro.silva",
                     "local_ip": "10.10.3.44", "detection": "quarantine",
                     "threat_name": "PUA.Toolbar.Bundle", "severity": "low"}),
        ]

    return [(stype, _tag_demo(scenario, uid, idx, item)) for idx, (stype, item) in enumerate(raw_items, start=1)]


def simulate(
    db: Session, scenario: SimulationScenario, minutes_ago: int | None, actor: Actor
) -> SimulateResult:
    """Generate DEMO raw events for ``scenario`` and feed them through ``ingestion_service.ingest``."""
    sources = ensure_default_sources(db)
    now = utcnow()
    offset_mins = minutes_ago if minutes_ago is not None else 6
    # Ensure generated timestamps stay <= now so parse_timestamp never caps them to identical timestamps.
    base_time = now - timedelta(minutes=max(offset_mins, 4))

    batches_by_source: dict[str, list[dict[str, Any]]] = {}
    for stype, payload in build_scenario_batches(scenario, base_time):
        batches_by_source.setdefault(stype, []).append(payload)

    accepted = 0
    duplicates = 0
    rejected = 0
    event_ids: list[int] = []
    errors = []

    for stype, payloads in batches_by_source.items():
        outcome = ingestion_service.ingest(db, sources[stype], payloads, channel="simulator", actor=actor)
        accepted += outcome.accepted
        duplicates += outcome.duplicates
        rejected += outcome.rejected
        event_ids.extend(outcome.event_ids)
        errors.extend(outcome.errors)

    audit.record(
        db,
        module="events",
        action="simulate",
        actor=actor,
        details={"scenario": scenario, "demo": True, "accepted": accepted, "event_ids_count": len(event_ids)},
    )
    return SimulateResult(
        accepted=accepted,
        duplicates=duplicates,
        rejected=rejected,
        event_ids=event_ids,
        errors=errors,
        scenario=scenario,
        demo=True,
    )
