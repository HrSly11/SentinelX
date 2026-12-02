"""Unit tests for the pure deterministic multi-source correlation evaluator."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.services.correlation.evaluator import (
    EventView,
    RuleView,
    compute_risk,
    evaluate,
    severity_band,
)

BASE_TIME = datetime(2026, 11, 4, 1, 0, 0, tzinfo=timezone.utc)


def _vpn_cred_rule() -> RuleView:
    return RuleView(
        id=1,
        name="Compromiso de credenciales vía VPN",
        group_by="username",
        window_minutes=15,
        min_source_types=2,
        required_source_types=("active_directory", "vpn"),
        conditions=(
            {"source_type": "active_directory", "event_types": ["auth_failure"], "min_count": 3},
            {"source_type": "vpn", "event_types": ["vpn_connect"], "min_count": 1},
        ),
        min_events=4,
        base_severity="high",
        base_score=55,
        suppression_minutes=60,
    )


def _campaign_rule() -> RuleView:
    return RuleView(
        id=2,
        name="Campaña multi-etapa",
        group_by="username",
        window_minutes=15,
        min_source_types=3,
        required_source_types=(),
        conditions=(),
        min_events=4,
        base_severity="critical",
        base_score=65,
        suppression_minutes=60,
    )


def test_severity_band_boundaries() -> None:
    assert severity_band(0) == "low"
    assert severity_band(39) == "low"
    assert severity_band(40) == "medium"
    assert severity_band(64) == "medium"
    assert severity_band(65) == "high"
    assert severity_band(84) == "high"
    assert severity_band(85) == "critical"
    assert severity_band(100) == "critical"


def test_compute_risk_caps_per_source_and_adds_ioc_and_diversity_bonuses() -> None:
    rule = _vpn_cred_rule()
    events = [
        EventView(1, "active_directory", "auth_failure", "low", BASE_TIME, username="jperez"),
        EventView(2, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=1), username="jperez"),
        EventView(3, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=2), username="jperez"),
        EventView(4, "vpn", "vpn_connect", "info", BASE_TIME + timedelta(minutes=3), username="jperez"),
    ]
    score, sev = compute_risk(rule, events)
    assert score == 57
    assert sev == "high"

    # Flooding 20 more AD low events must NOT inflate risk score
    flooded = events + [
        EventView(10 + i, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=4), username="jperez")
        for i in range(20)
    ]
    flooded_score, _ = compute_risk(rule, flooded)
    assert flooded_score == score

    # Adding IoC match and a 3rd source (EDR high=10) increases diversity (+5) and IoC (+15) -> 57+10+5+15 = 87
    enriched = events + [
        EventView(
            99,
            "edr",
            "malware_detected",
            "high",
            BASE_TIME + timedelta(minutes=5),
            username="jperez",
            ioc_match=True,
        )
    ]
    high_score, high_sev = compute_risk(rule, enriched)
    assert high_score == 87
    assert high_sev == "critical"


def test_single_source_and_out_of_window_events_do_not_correlate() -> None:
    rule = _vpn_cred_rule()
    single_source = [
        EventView(i, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=i), username="jperez")
        for i in range(1, 8)
    ]
    assert evaluate([rule], single_source) == []

    out_of_window = [
        EventView(1, "active_directory", "auth_failure", "low", BASE_TIME, username="jperez"),
        EventView(2, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=1), username="jperez"),
        EventView(3, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=2), username="jperez"),
        EventView(4, "vpn", "vpn_connect", "info", BASE_TIME + timedelta(minutes=30), username="jperez"),
    ]
    assert evaluate([rule], out_of_window) == []


def test_allowlist_excludes_configured_ips_and_users() -> None:
    rule = _vpn_cred_rule()
    events = [
        EventView(1, "active_directory", "auth_failure", "low", BASE_TIME, username="svc_scanner"),
        EventView(2, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=1), username="svc_scanner"),
        EventView(3, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=2), username="svc_scanner"),
        EventView(4, "vpn", "vpn_connect", "info", BASE_TIME + timedelta(minutes=3), username="svc_scanner"),
    ]
    assert evaluate([rule], events, allow_users={"SVC_SCANNER"}) == []
    assert len(evaluate([rule], events)) == 1


def test_deoverlap_folds_overlapping_lower_risk_match_into_strongest_match() -> None:
    r_cred = _vpn_cred_rule()
    r_camp = _campaign_rule()
    events = [
        EventView(1, "active_directory", "auth_failure", "low", BASE_TIME, username="jperez"),
        EventView(2, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=1), username="jperez"),
        EventView(3, "active_directory", "auth_failure", "low", BASE_TIME + timedelta(minutes=2), username="jperez"),
        EventView(4, "vpn", "vpn_connect", "info", BASE_TIME + timedelta(minutes=3), username="jperez"),
        EventView(5, "edr", "malware_detected", "high", BASE_TIME + timedelta(minutes=4), username="jperez"),
    ]
    matches = evaluate([r_cred, r_camp], events)
    assert len(matches) == 1
    winner = matches[0]
    assert winner.rule.name == "Campaña multi-etapa"
    assert "Compromiso de credenciales vía VPN" in winner.also_matched
    assert "Compromiso de credenciales vía VPN" in winner.summary()
