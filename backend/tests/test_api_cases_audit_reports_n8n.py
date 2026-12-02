"""Integration tests for alerts, incidents, audit hash-chain & DB immutability, PDF/DOCX/XLSX reports and n8n."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import get_settings


def test_alerts_and_incidents_full_lifecycle(
    client: TestClient, analyst_headers: dict[str, str], admin_headers: dict[str, str]
) -> None:
    # Seed a multi-source campaign and run correlation to produce real alerts
    assert (
        client.post(
            "/api/v1/events/simulate",
            headers=analyst_headers,
            json={"scenario": "bruteforce_vpn", "minutes_ago": 6},
        ).status_code
        == 200
    )
    assert client.post("/api/v1/correlations/run", headers=analyst_headers, json={"window_minutes": 30}).status_code == 200

    alerts = client.get("/api/v1/alerts", headers=analyst_headers).json()
    assert alerts["total"] >= 1
    alert_id = alerts["items"][0]["id"]

    options = client.get("/api/v1/users/options", headers=analyst_headers).json()
    analyst_id = next(u["id"] for u in options if u["username"] == "analista")

    # Assign and transition alert to investigating + add technical comment
    upd = client.patch(
        f"/api/v1/alerts/{alert_id}",
        headers=analyst_headers,
        json={
            "status": "investigating",
            "assigned_to_id": analyst_id,
            "comment": "Se inicia investigación de accesos VPN sospechosos.",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "investigating"
    assert upd.json()["assigned_to"]["id"] == analyst_id

    cmt = client.post(
        f"/api/v1/alerts/{alert_id}/comments",
        headers=analyst_headers,
        json={"comment": "Se verificó origen externo no autorizado."},
    )
    assert cmt.status_code == 201

    # Escalate alert to incident -> sequential code INC-YYYY-0001
    esc = client.post(
        f"/api/v1/alerts/{alert_id}/incident",
        headers=analyst_headers,
        json={"title": "Compromiso VPN confirmado", "severity": "high", "assigned_to_id": analyst_id},
    )
    assert esc.status_code == 201
    inc_1 = esc.json()
    assert inc_1["code"].startswith("INC-") and inc_1["code"].endswith("-0001")
    inc_id = inc_1["id"]

    # Escalating the same alert again must fail with 409 Conflict
    esc_dup = client.post(f"/api/v1/alerts/{alert_id}/incident", headers=analyst_headers, json={})
    assert esc_dup.status_code == 409

    # Create standalone incident -> sequential code INC-YYYY-0002
    inc_2_resp = client.post(
        "/api/v1/incidents",
        headers=analyst_headers,
        json={
            "title": "Revisión preventiva de controlador de dominio",
            "description": "Actividad inusual detectada durante monitoreo.",
            "severity": "medium",
            "impact": "Bajo impacto operativo inicial.",
        },
    )
    assert inc_2_resp.status_code == 201
    assert inc_2_resp.json()["code"].endswith("-0002")

    # Resolving an incident WITHOUT resolution summary must fail with 422 validation_error
    bad_resolve = client.patch(
        f"/api/v1/incidents/{inc_id}",
        headers=analyst_headers,
        json={"status": "resolved"},
    )
    assert bad_resolve.status_code == 422
    assert bad_resolve.json()["error"]["code"] == "validation_error"

    # Record containment action and resolve with mandatory resolution text
    act = client.post(
        f"/api/v1/incidents/{inc_id}/actions",
        headers=analyst_headers,
        json={"action_type": "containment", "description": "Bloqueo de IP en firewall y revocación de sesión VPN."},
    )
    assert act.status_code == 201

    ok_resolve = client.patch(
        f"/api/v1/incidents/{inc_id}",
        headers=analyst_headers,
        json={
            "status": "resolved",
            "resolution": "Credenciales rotadas, MFA reforzado e IP maliciosa bloqueada.",
        },
    )
    assert ok_resolve.status_code == 200
    assert ok_resolve.json()["status"] == "resolved"
    assert ok_resolve.json()["resolved_at"] is not None

    detail = client.get(f"/api/v1/incidents/{inc_id}", headers=admin_headers).json()
    assert len(detail["history"]) >= 3
    assert len(detail["alerts"]) == 1


def test_audit_hash_chain_verification_immutability_trigger_and_module_sessions(
    client: TestClient,
    auditor_headers: dict[str, str],
    analyst_headers: dict[str, str],
    db_session: Session,
) -> None:
    # Module session enter -> non-owner cannot exit -> owner exits cleanly
    entered = client.post(
        "/api/v1/audit/module-sessions/enter",
        headers=analyst_headers,
        json={"module": "correlations"},
    )
    assert entered.status_code == 201
    ms_id = entered.json()["id"]

    other_exit = client.post(f"/api/v1/audit/module-sessions/{ms_id}/exit", headers=auditor_headers)
    assert other_exit.status_code == 403

    own_exit = client.post(f"/api/v1/audit/module-sessions/{ms_id}/exit", headers=analyst_headers)
    assert own_exit.status_code == 200
    assert own_exit.json()["duration_seconds"] >= 0

    listed_ms = client.get("/api/v1/audit/module-sessions?module=correlations", headers=auditor_headers)
    assert listed_ms.status_code == 200
    assert listed_ms.json()["total"] == 1

    # Verify cryptographic SHA-256 hash chain across all audit logs
    verified = client.get("/api/v1/audit/verify", headers=auditor_headers)
    assert verified.status_code == 200
    vbody = verified.json()
    assert vbody["valid"] is True
    assert vbody["checked"] >= 6
    assert vbody["first_invalid_id"] is None

    # Direct SQL UPDATE and DELETE on audit_logs MUST be rejected by PostgreSQL trigger trg_audit_logs_immutable
    with pytest.raises(DBAPIError) as upd_exc:
        db_session.execute(text("UPDATE audit_logs SET action = 'tampered' WHERE id = 1"))
    db_session.rollback()
    assert "inmutable" in str(upd_exc.value).lower()

    with pytest.raises(DBAPIError) as del_exc:
        db_session.execute(text("DELETE FROM audit_logs WHERE id = 1"))
    db_session.rollback()
    assert "inmutable" in str(del_exc.value).lower()


def test_reports_generation_pdf_docx_xlsx_and_history(
    client: TestClient, supervisor_headers: dict[str, str], analyst_headers: dict[str, str]
) -> None:
    # Populate telemetry + correlations so reports contain rich charts and tables
    client.post("/api/v1/events/simulate", headers=analyst_headers, json={"scenario": "campaign", "minutes_ago": 10})
    client.post("/api/v1/correlations/run", headers=analyst_headers, json={"window_minutes": 30})

    types_resp = client.get("/api/v1/reports/types", headers=supervisor_headers)
    assert types_resp.status_code == 200
    assert len(types_resp.json()) == 13

    now = datetime.now(timezone.utc)
    period = {
        "date_from": (now - timedelta(days=1)).isoformat(),
        "date_to": (now + timedelta(minutes=5)).isoformat(),
    }

    pdf_resp = client.post(
        "/api/v1/reports/generate",
        headers=supervisor_headers,
        json={"report_type": "executive_summary", "format": "pdf", **period},
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 1500

    docx_resp = client.post(
        "/api/v1/reports/generate",
        headers=supervisor_headers,
        json={"report_type": "alerts", "format": "docx", **period},
    )
    assert docx_resp.status_code == 200
    assert "wordprocessingml" in docx_resp.headers["content-type"]
    assert docx_resp.content.startswith(b"PK\x03\x04")
    assert len(docx_resp.content) > 2000

    xlsx_resp = client.post(
        "/api/v1/reports/generate",
        headers=supervisor_headers,
        json={"report_type": "events_summary", "format": "xlsx", **period},
    )
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml" in xlsx_resp.headers["content-type"]
    assert xlsx_resp.content.startswith(b"PK\x03\x04")
    assert len(xlsx_resp.content) > 1500

    hist = client.get("/api/v1/reports/history", headers=supervisor_headers).json()
    assert hist["total"] == 3


def test_dashboard_config_iocs_health_and_n8n_integration(
    client: TestClient, admin_headers: dict[str, str], analyst_headers: dict[str, str]
) -> None:
    settings = get_settings()

    # Public liveness and authenticated service health
    assert client.get("/api/v1/health").status_code == 200
    services = client.get("/api/v1/health/services", headers=admin_headers)
    assert services.status_code == 200
    svc_names = {s["name"] for s in services.json()}
    assert svc_names == {"postgresql", "ollama", "n8n", "slack", "langflow", "scheduler"}

    # Configuration list & update
    cfg_items = client.get("/api/v1/config", headers=admin_headers).json()
    assert len(cfg_items) >= 8
    upd_cfg = client.put(
        "/api/v1/config/correlation.interval_minutes",
        headers=admin_headers,
        json={"value": 10},
    )
    assert upd_cfg.status_code == 200
    assert int(upd_cfg.json()["value"]) == 10

    # IoC CRUD + duplicate conflict
    ioc_res = client.post(
        "/api/v1/iocs",
        headers=analyst_headers,
        json={
            "ioc_type": "ip",
            "value": "203.0.113.250",
            "description": "IP sospechosa detectada en laboratorio",
            "severity": "high",
            "source": "SOC-Interno",
        },
    )
    assert ioc_res.status_code == 201
    ioc_id = ioc_res.json()["id"]

    dup_ioc = client.post(
        "/api/v1/iocs",
        headers=analyst_headers,
        json={"ioc_type": "ip", "value": "203.0.113.250", "severity": "high"},
    )
    assert dup_ioc.status_code == 409
    assert client.delete(f"/api/v1/iocs/{ioc_id}", headers=analyst_headers).status_code == 204

    # Simulate recon scenario and invoke n8n service endpoints (401 without key, 200 with X-Service-Key)
    sim = client.post(
        "/api/v1/events/simulate",
        headers=analyst_headers,
        json={"scenario": "recon", "minutes_ago": 5},
    ).json()
    ev_ids = sim["event_ids"]

    assert client.get("/api/v1/integrations/n8n/heartbeat").status_code == 401
    svc_headers = {"X-Service-Key": settings.service_api_key}
    assert client.get("/api/v1/integrations/n8n/heartbeat", headers=svc_headers).status_code == 200

    now = datetime.now(timezone.utc)
    n8n_corr = client.post(
        "/api/v1/integrations/n8n/correlate",
        headers=svc_headers,
        json={
            "groups": [
                {
                    "group_key_type": "src_ip",
                    "group_key_value": "45.155.205.99",
                    "event_ids": ev_ids,
                    "source_types": ["firewall", "vpn"],
                }
            ],
            "window_start": (now - timedelta(minutes=20)).isoformat(),
            "window_end": (now + timedelta(minutes=1)).isoformat(),
        },
    )
    assert n8n_corr.status_code == 200
    n8n_body = n8n_corr.json()
    assert n8n_body["run_id"] >= 1
    assert len(n8n_body["correlations"]) >= 1
    assert n8n_body["correlations"][0]["alert_id"] is not None

    n8n_aud = client.post(
        "/api/v1/integrations/n8n/audit",
        headers=svc_headers,
        json={"action": "workflow_completed", "details": {"run_id": n8n_body["run_id"]}},
    )
    assert n8n_aud.status_code == 200
    assert n8n_aud.json()["ok"] is True

    # Dashboard summary reflects telemetry, correlations and alerts
    dash = client.get("/api/v1/dashboard/summary", headers=admin_headers)
    assert dash.status_code == 200
    dbody = dash.json()
    assert dbody["kpis"]["total_events"] >= len(ev_ids)
    assert dbody["kpis"]["correlations"] >= 1
    assert dbody["kpis"]["alerts"] >= 1
