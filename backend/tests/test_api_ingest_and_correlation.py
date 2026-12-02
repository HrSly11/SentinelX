"""Integration tests for sources, webhook/API ingestion, deduplication, IoCs and correlation scenarios."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_source_lifecycle_key_rotation_dedup_and_ioc_matching(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    # Create a new webhook firewall source
    created = client.post(
        "/api/v1/sources",
        headers=admin_headers,
        json={
            "name": "Firewall Sucursal Norte",
            "source_type": "firewall",
            "integration_type": "webhook",
            "vendor": "Fortinet",
            "description": "Concentrador perimetral de prueba",
        },
    )
    assert created.status_code == 201
    src_body = created.json()
    source_id = src_body["id"]
    key_1 = src_body["ingest_key"]
    assert key_1 and len(key_1) > 16

    # Invalid ingest key returns 401
    bad_key = client.post(
        f"/api/v1/ingest/{source_id}",
        headers={"X-Ingest-Key": "wrong-ingest-key"},
        json={"action": "deny", "src_ip": "185.220.101.42", "dst_ip": "10.0.0.10"},
    )
    assert bad_key.status_code == 401

    # Rotate key: old key must stop working, new key must succeed
    rotated = client.post(f"/api/v1/sources/{source_id}/rotate-key", headers=admin_headers)
    assert rotated.status_code == 200
    key_2 = rotated.json()["ingest_key"]
    assert key_2 != key_1
    assert (
        client.post(
            f"/api/v1/ingest/{source_id}",
            headers={"X-Ingest-Key": key_1},
            json={"action": "deny", "src_ip": "185.220.101.42", "dst_ip": "10.0.0.10"},
        ).status_code
        == 401
    )

    # Ingest batch with: 1 valid IoC-matching event, 1 exact duplicate, and 1 malformed event
    raw_event = {
        "timestamp": "2026-11-04T00:55:00Z",
        "action": "deny",
        "src_ip": "185.220.101.42",  # Seeded active IoC IP!
        "dst_ip": "10.0.0.10",
        "dst_port": 445,
        "signature": "TCP Port Scan",
        "external_id": "fw-evt-001",
    }
    ingested = client.post(
        f"/api/v1/ingest/{source_id}",
        headers={"X-Ingest-Key": key_2},
        json={"events": [raw_event, raw_event, {"action": "invalid_action"}]},
    )
    assert ingested.status_code == 200
    res = ingested.json()
    assert res["accepted"] == 1
    assert res["duplicates"] == 1
    assert res["rejected"] == 1
    assert len(res["event_ids"]) == 2
    assert len(res["errors"]) == 1

    # Inspect stored primary event and duplicate event
    ev_primary = client.get(f"/api/v1/events/{res['event_ids'][0]}", headers=admin_headers).json()
    ev_dup = client.get(f"/api/v1/events/{res['event_ids'][1]}", headers=admin_headers).json()
    assert ev_primary["ioc_match"] is True
    assert ev_primary["is_duplicate"] is False
    assert ev_dup["is_duplicate"] is True
    assert ev_dup["duplicate_of_id"] == ev_primary["id"]
    assert any(step["stage"] == "deduplicated" for step in ev_dup["trace"])

    # Source connection test reflects connected state
    tested = client.post(f"/api/v1/sources/{source_id}/test", headers=admin_headers)
    assert tested.status_code == 200
    assert tested.json()["status"] == "connected"

    # Setting source inactive blocks further ingestion with 409 Conflict
    deact = client.put(
        f"/api/v1/sources/{source_id}",
        headers=admin_headers,
        json={
            "name": "Firewall Sucursal Norte",
            "source_type": "firewall",
            "integration_type": "webhook",
            "vendor": "Fortinet",
            "description": "Concentrador perimetral de prueba",
            "operational_status": "inactive",
        },
    )
    assert deact.status_code == 200
    blocked = client.post(
        f"/api/v1/ingest/{source_id}",
        headers={"X-Ingest-Key": key_2},
        json=raw_event,
    )
    assert blocked.status_code == 409


def test_noise_scenario_produces_zero_correlations_and_zero_alerts(
    client: TestClient, analyst_headers: dict[str, str]
) -> None:
    sim = client.post(
        "/api/v1/events/simulate",
        headers=analyst_headers,
        json={"scenario": "noise", "minutes_ago": 5},
    )
    assert sim.status_code == 200
    assert sim.json()["accepted"] >= 4

    run = client.post(
        "/api/v1/correlations/run",
        headers=analyst_headers,
        json={"window_minutes": 30},
    )
    assert run.status_code == 200
    run_body = run.json()
    assert run_body["events_scanned"] >= 4
    assert run_body["correlations_created"] == 0
    assert run_body["alerts_created"] == 0

    alerts = client.get("/api/v1/alerts", headers=analyst_headers).json()
    assert alerts["total"] == 0


def test_campaign_scenario_correlates_generates_alerts_notifications_and_suppresses_duplicates(
    client: TestClient, analyst_headers: dict[str, str], admin_headers: dict[str, str]
) -> None:
    sim = client.post(
        "/api/v1/events/simulate",
        headers=analyst_headers,
        json={"scenario": "campaign", "minutes_ago": 8},
    )
    assert sim.status_code == 200
    sim_body = sim.json()
    assert sim_body["accepted"] >= 6

    run_1 = client.post(
        "/api/v1/correlations/run",
        headers=analyst_headers,
        json={"window_minutes": 30},
    )
    assert run_1.status_code == 200
    r1 = run_1.json()
    assert r1["correlations_created"] >= 1
    assert r1["alerts_created"] >= 1

    # Inspect correlation detail, graph nodes/edges and grounded deterministic AI fallback
    corrs = client.get("/api/v1/correlations", headers=analyst_headers).json()
    assert corrs["total"] >= 1
    corr_id = corrs["items"][0]["id"]

    detail = client.get(f"/api/v1/correlations/{corr_id}", headers=analyst_headers)
    assert detail.status_code == 200
    dbody = detail.json()
    assert len(dbody["source_types"]) >= 2
    assert len(dbody["events"]) >= 4
    assert len(dbody["graph"]["nodes"]) >= 6
    assert len(dbody["graph"]["edges"]) >= 6
    assert dbody["ai_analysis"] is not None
    assert dbody["ai_analysis"]["status"] == "fallback"
    valid_ev_ids = {ev["id"] for ev in dbody["events"]}
    for fact in dbody["ai_analysis"]["observed_facts"]:
        assert set(fact["event_ids"]).issubset(valid_ev_ids)

    # Correlated event trace includes correlated and alerted stages
    ev_id = dbody["events"][0]["id"]
    ev_detail = client.get(f"/api/v1/events/{ev_id}", headers=analyst_headers).json()
    stages = [s["stage"] for s in ev_detail["trace"]]
    assert "correlated" in stages
    assert "alerted" in stages

    # In-app notifications created for users with alerts:read & simulated Slack notification recorded
    unread = client.get("/api/v1/notifications/me/unread-count", headers=analyst_headers).json()
    assert unread["count"] >= 1

    slack_notifs = client.get(
        "/api/v1/notifications?channel=slack", headers=admin_headers
    ).json()
    assert slack_notifs["total"] >= 1
    assert slack_notifs["items"][0]["status"] == "simulated"

    # Mark all notifications read
    assert client.post("/api/v1/notifications/read-all", headers=analyst_headers).status_code == 204
    assert client.get("/api/v1/notifications/me/unread-count", headers=analyst_headers).json()["count"] == 0

    # Re-running correlation within suppression_minutes updates existing correlation instead of duplicating alerts
    run_2 = client.post(
        "/api/v1/correlations/run",
        headers=analyst_headers,
        json={"window_minutes": 30},
    ).json()
    assert run_2["correlations_created"] == 0
    assert run_2["alerts_created"] == 0
    assert run_2["correlations_updated"] >= 1


def test_correlation_defers_audit_locks_until_after_external_ai_and_slack_calls(
    client: TestClient,
    admin_headers: dict[str, str],
    analyst_headers: dict[str, str],
    auditor_headers: dict[str, str],
    monkeypatch,
) -> None:
    """Verify [W-01]: all Ollama and Slack HTTP calls complete before any audit advisory lock is acquired."""
    from types import SimpleNamespace

    from langchain_core.runnables import RunnableLambda

    from app.services import audit, notification_service
    from app.services.ai import analyzer

    # Seed two independent multi-source campaigns so the loop processes >= 2 matches
    assert (
        client.post(
            "/api/v1/events/simulate",
            headers=analyst_headers,
            json={"scenario": "campaign", "minutes_ago": 7},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/events/simulate",
            headers=analyst_headers,
            json={"scenario": "recon", "minutes_ago": 5},
        ).status_code
        == 200
    )
    assert client.put("/api/v1/config/ai.enabled", headers=admin_headers, json={"value": True}).status_code == 200
    assert (
        client.put(
            "/api/v1/config/notifications.slack_min_severity",
            headers=admin_headers,
            json={"value": "medium"},
        ).status_code
        == 200
    )

    call_order: list[str] = []
    real_audit_record = audit.record

    def _spy_audit_record(db, **kwargs):
        call_order.append(f"audit:{kwargs.get('module')}:{kwargs.get('action')}")
        return real_audit_record(db, **kwargs)

    def _fake_chat_ollama(**_kwargs):
        def _invoke(_prompt_val):
            call_order.append("external:ollama")
            raise RuntimeError("Ollama offline simulado")

        return RunnableLambda(_invoke)

    def _fake_slack_post(url, **kwargs):
        call_order.append("external:slack")
        return SimpleNamespace(status_code=200)

    fake_settings = notification_service.get_settings().model_copy(
        update={"slack_webhook_url": "https://hooks.slack.com/services/T000/B000/TEST"}
    )
    monkeypatch.setattr(audit, "record", _spy_audit_record)
    monkeypatch.setattr(analyzer, "ChatOllama", _fake_chat_ollama)
    monkeypatch.setattr(notification_service, "get_settings", lambda: fake_settings)
    monkeypatch.setattr(notification_service.httpx, "post", _fake_slack_post)

    run_resp = client.post("/api/v1/correlations/run", headers=analyst_headers, json={"window_minutes": 30})
    assert run_resp.status_code == 200
    assert run_resp.json()["correlations_created"] >= 2

    external_indices = [idx for idx, tag in enumerate(call_order) if tag.startswith("external:")]
    audit_indices = [idx for idx, tag in enumerate(call_order) if tag.startswith("audit:")]
    assert len([t for t in call_order if t == "external:ollama"]) >= 2
    assert len([t for t in call_order if t == "external:slack"]) >= 2
    assert audit_indices, "Expected deferred audit entries to be emitted"
    assert max(external_indices) < min(audit_indices), (
        f"Audit lock acquired before external HTTP calls finished: {call_order}"
    )

    verified = client.get("/api/v1/audit/verify", headers=auditor_headers).json()
    assert verified["valid"] is True


def test_correlation_failure_persists_isolated_audit_entry_across_rollback(
    client: TestClient,
    auditor_headers: dict[str, str],
    db_session,
    monkeypatch,
) -> None:
    """Verify [S-01]: correlation engine failure audit log survives session rollback."""
    import pytest

    from app.services.correlation import engine, evaluator

    def _boom(*_args, **_kwargs):
        raise RuntimeError("Fallo interno simulado en evaluador")

    monkeypatch.setattr(evaluator, "evaluate", _boom)

    with pytest.raises(RuntimeError, match="Fallo interno simulado"):
        engine.run_correlation(db_session, trigger="manual")

    logs = client.get(
        "/api/v1/audit/logs?module=correlation&action=correlation_run&result=failure",
        headers=auditor_headers,
    ).json()
    assert logs["total"] == 1
    assert "Fallo interno simulado" in (logs["items"][0]["details"] or {}).get("error", "")

    runs = client.get("/api/v1/correlations/runs", headers=auditor_headers).json()
    failed_runs = [r for r in runs["items"] if r["status"] == "failed"]
    assert len(failed_runs) == 1
    assert "Fallo interno simulado" in (failed_runs[0]["error"] or "")
    assert str(failed_runs[0]["id"]) == str(logs["items"][0]["entity_id"])

    verified = client.get("/api/v1/audit/verify", headers=auditor_headers).json()
    assert verified["valid"] is True

