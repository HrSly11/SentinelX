"""Unit tests for raw telemetry normalization and event fingerprinting."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.ingestion_service import fingerprint
from app.services.normalization import (
    NormalizationError,
    normalize,
    normalize_active_directory,
    normalize_edr,
    normalize_firewall,
    normalize_ip,
    normalize_port,
    normalize_username,
    normalize_vpn,
    parse_timestamp,
)

FIXED_NOW = datetime(2026, 11, 4, 1, 0, 0, tzinfo=timezone.utc)


def test_normalize_username_variants() -> None:
    assert normalize_username(r"CORP\JPerez") == "jperez"
    assert normalize_username("JPerez@corp.local") == "jperez"
    assert normalize_username("  DOMAIN\\admin@sub.corp.local  ") == "admin"
    assert normalize_username("analista\x00\x07") == "analista"
    assert normalize_username("") is None
    assert normalize_username(None) is None
    assert normalize_username({"nested": "bad"}) is None


def test_normalize_ip_and_port() -> None:
    assert normalize_ip("185.220.101.42") == "185.220.101.42"
    assert normalize_ip("2001:0db8::1") == "2001:db8::1"
    assert normalize_ip("999.999.1.1") is None
    assert normalize_ip("not-an-ip") is None
    assert normalize_ip(None) is None

    assert normalize_port("443") == 443
    assert normalize_port(0) == 0
    assert normalize_port(65535) == 65535
    assert normalize_port(70000) is None
    assert normalize_port(-1) is None
    assert normalize_port("abc") is None


def test_parse_timestamp_formats_and_future_cap() -> None:
    iso = parse_timestamp("2026-11-04T00:45:00Z", FIXED_NOW)
    assert iso == datetime(2026, 11, 4, 0, 45, 0, tzinfo=timezone.utc)

    naive = parse_timestamp("2026-11-04T00:30:00", FIXED_NOW)
    assert naive.tzinfo == timezone.utc

    epoch_sec = parse_timestamp(int(FIXED_NOW.timestamp()) - 60, FIXED_NOW)
    assert epoch_sec == FIXED_NOW - timedelta(seconds=60)

    epoch_ms = parse_timestamp((int(FIXED_NOW.timestamp()) - 120) * 1000, FIXED_NOW)
    assert epoch_ms == FIXED_NOW - timedelta(seconds=120)

    far_future = parse_timestamp((FIXED_NOW + timedelta(hours=3)).isoformat(), FIXED_NOW)
    assert far_future == FIXED_NOW

    assert parse_timestamp(None, FIXED_NOW) == FIXED_NOW

    with pytest.raises(NormalizationError):
        parse_timestamp("not-a-timestamp", FIXED_NOW)


def test_normalize_vpn_events() -> None:
    ev = normalize_vpn(
        {
            "action": "connect",
            "user": r"CORP\MGarza",
            "client_ip": "185.220.101.42",
            "assigned_ip": "10.8.0.25",
            "device": "LAPTOP-09",
            "country": "DE",
            "timestamp": "2026-11-04T00:50:00Z",
        },
        FIXED_NOW,
    )
    assert ev.event_type == "vpn_connect"
    assert ev.category == "remote_access"
    assert ev.username == "mgarza"
    assert ev.src_ip == "185.220.101.42"
    assert ev.dst_ip == "10.8.0.25"
    assert ev.outcome == "success"
    assert "(DE)" in ev.message

    failed = normalize_vpn({"action": "auth_failed", "user": "mgarza", "client_ip": "185.220.101.42"}, FIXED_NOW)
    assert failed.event_type == "vpn_auth_failure"
    assert failed.outcome == "failure"

    with pytest.raises(NormalizationError):
        normalize_vpn({"action": "reboot_gateway"}, FIXED_NOW)


def test_normalize_edr_events() -> None:
    ev = normalize_edr(
        {
            "detection": "malware",
            "hostname": "WS-FINANZAS-04",
            "user": "mgarza@corp.local",
            "local_ip": "10.20.4.19",
            "threat_name": "CredentialDumper.Win64",
            "severity": "critical",
        },
        FIXED_NOW,
    )
    assert ev.event_type == "malware_detected"
    assert ev.category == "endpoint"
    assert ev.severity == "critical"
    assert ev.hostname == "WS-FINANZAS-04"
    assert ev.username == "mgarza"
    assert ev.outcome == "detected"

    quar = normalize_edr({"detection": "quarantine", "hostname": "WS-01"}, FIXED_NOW)
    assert quar.event_type == "edr_quarantine"
    assert quar.outcome == "quarantined"

    with pytest.raises(NormalizationError):
        normalize_edr({"detection": "malware"}, FIXED_NOW)

    with pytest.raises(NormalizationError):
        normalize_edr({"detection": "unknown_type", "hostname": "WS-01"}, FIXED_NOW)


def test_normalize_firewall_events() -> None:
    scan = normalize_firewall(
        {
            "action": "deny",
            "src_ip": "45.155.205.99",
            "dst_ip": "203.0.113.10",
            "dst_port": 3389,
            "signature": "TCP SYN Port Scan Detected",
        },
        FIXED_NOW,
    )
    assert scan.event_type == "port_scan"
    assert scan.category == "network"
    assert scan.dst_port == 3389
    assert scan.outcome == "blocked"

    ids = normalize_firewall(
        {"action": "drop", "src_ip": "45.155.205.99", "dst_ip": "10.0.0.5", "signature": "IDS Exploit Attempt"},
        FIXED_NOW,
    )
    assert ids.event_type == "ids_alert"

    ids_punct = normalize_firewall(
        {"action": "drop", "src_ip": "45.155.205.99", "dst_ip": "10.0.0.5", "signature": "SURICATA IDS: SQL Injection"},
        FIXED_NOW,
    )
    assert ids_punct.event_type == "ids_alert"

    allowed = normalize_firewall({"action": "allow", "src_ip": "10.0.0.10", "dst_ip": "8.8.8.8"}, FIXED_NOW)
    assert allowed.event_type == "connection_allowed"
    assert allowed.outcome == "allowed"

    with pytest.raises(NormalizationError):
        normalize_firewall({"action": "deny", "src_ip": "bad-ip"}, FIXED_NOW)


def test_normalize_active_directory_events() -> None:
    fail = normalize_active_directory(
        {"event_id": 4625, "target_user": r"CORP\jperez", "source_ip": "185.220.101.42", "workstation": "DC-01"},
        FIXED_NOW,
    )
    assert fail.event_type == "auth_failure"
    assert fail.category == "authentication"
    assert fail.username == "jperez"
    assert fail.outcome == "failure"

    priv = normalize_active_directory(
        {"event_id": 4672, "target_user": "jperez", "group": "Domain Admins"},
        FIXED_NOW,
    )
    assert priv.event_type == "privilege_change"
    assert priv.severity == "high"
    assert priv.outcome == "success"
    assert "Domain Admins" in priv.message

    unknown = normalize_active_directory({"event_id": 9999, "target_user": "svc_backup"}, FIXED_NOW)
    assert unknown.event_type == "other"

    with pytest.raises(NormalizationError):
        normalize_active_directory({"event_id": "not-an-int"}, FIXED_NOW)


def test_normalize_dispatch_and_fingerprint_determinism() -> None:
    prenormalized = normalize(
        "vpn",
        {"event_type": "port_scan", "src_ip": "198.51.100.77", "message": "Pre-normalized event"},
        FIXED_NOW,
    )
    assert prenormalized.event_type == "port_scan"

    ev_a = normalize_vpn(
        {"action": "connect", "user": "jperez", "client_ip": "185.220.101.42", "timestamp": "2026-11-04T00:50:00.123Z"},
        FIXED_NOW,
    )
    ev_b = normalize_vpn(
        {"action": "connect", "user": "jperez", "client_ip": "185.220.101.42", "timestamp": "2026-11-04T00:50:00.987Z"},
        FIXED_NOW,
    )
    assert fingerprint(1, ev_a) == fingerprint(1, ev_b)
    assert fingerprint(1, ev_a) != fingerprint(2, ev_a)

    with pytest.raises(NormalizationError):
        normalize("vpn", ["not", "a", "dict"], FIXED_NOW)  # type: ignore[arg-type]
