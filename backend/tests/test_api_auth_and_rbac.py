"""Integration tests for authentication, lockout, token rotation, sessions, password reset and RBAC."""

from __future__ import annotations

import logging
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog


def test_login_me_refresh_rotation_and_reuse_detection(client: TestClient, db_session: Session) -> None:
    settings = get_settings()
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"username": "analista", "password": settings.seed_analyst_password},
    )
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["username"] == "analista"
    assert "soc_analyst" in body["user"]["roles"]
    assert "alerts:write" in body["user"]["permissions"]

    access_1 = body["access_token"]
    refresh_1 = body["refresh_token"]

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_1}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "analista@sentinelx.local"

    # Rotate refresh token -> receives a new refresh token
    rot_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot_resp.status_code == 200
    refresh_2 = rot_resp.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Reusing old refresh_1 must be rejected AND must revoke the underlying session
    reuse_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse_resp.status_code == 401
    assert reuse_resp.json()["error"]["code"] == "unauthorized"

    # Now even refresh_2 fails because the compromised session was revoked
    after_compromise = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert after_compromise.status_code == 401

    denied_log = db_session.execute(
        select(AuditLog).where(AuditLog.action == "token_refresh", AuditLog.result == "denied")
    ).scalar_one_or_none()
    assert denied_log is not None


def test_failed_login_lockout_and_audit_records(client: TestClient, db_session: Session) -> None:
    settings = get_settings()
    # Default security.max_failed_logins is 5
    for _ in range(5):
        bad = client.post("/api/v1/auth/login", json={"username": "analista", "password": "WrongPassword#1"})
        assert bad.status_code == 401

    # Even with the RIGHT password, login is now denied due to active lockout
    locked = client.post(
        "/api/v1/auth/login",
        json={"username": "analista", "password": settings.seed_analyst_password},
    )
    assert locked.status_code == 401
    assert "bloqueada" in locked.json()["error"]["message"].lower()

    denied = db_session.execute(
        select(AuditLog).where(AuditLog.module == "auth", AuditLog.action == "login", AuditLog.result == "denied")
    ).scalar_one_or_none()
    assert denied is not None
    assert denied.details and denied.details.get("reason") == "account_locked"


def test_logout_and_own_sessions_management(client: TestClient) -> None:
    settings = get_settings()
    r1 = client.post("/api/v1/auth/login", json={"username": "admin", "password": settings.seed_admin_password}).json()
    r2 = client.post("/api/v1/auth/login", json={"username": "admin", "password": settings.seed_admin_password}).json()

    h1 = {"Authorization": f"Bearer {r1['access_token']}"}
    h2 = {"Authorization": f"Bearer {r2['access_token']}"}

    sessions = client.get("/api/v1/auth/sessions", headers=h1)
    assert sessions.status_code == 200
    items = sessions.json()
    assert len(items) == 2
    other_session_id = next(s["id"] for s in items if not s["current"])

    # Revoke second session via own sessions endpoint
    rev = client.delete(f"/api/v1/auth/sessions/{other_session_id}", headers=h1)
    assert rev.status_code == 204
    assert client.get("/api/v1/auth/me", headers=h2).status_code == 401

    # Logout current session
    out = client.post("/api/v1/auth/logout", headers=h1)
    assert out.status_code == 204
    assert client.get("/api/v1/auth/me", headers=h1).status_code == 401


def test_password_reset_flow_and_change_password(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING, logger="sentinelx.auth")

    req = client.post("/api/v1/auth/password-reset/request", json={"email": "supervisor@sentinelx.local"})
    assert req.status_code == 202

    reset_records = [r for r in caplog.records if getattr(r, "reset_link", None)]
    assert len(reset_records) == 1
    link = str(getattr(reset_records[0], "reset_link"))
    token = parse_qs(urlsplit(link).query)["token"][0]

    new_pwd = "NuevaClaveSup#2026!"
    confirm = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": token, "new_password": new_pwd},
    )
    assert confirm.status_code == 204

    # Single-use token cannot be reused
    reuse = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": token, "new_password": "OtraClave#2026!"},
    )
    assert reuse.status_code == 422

    # Login with new password and change own password via /auth/me/password
    logged = client.post("/api/v1/auth/login", json={"username": "supervisor", "password": new_pwd})
    assert logged.status_code == 200
    headers = {"Authorization": f"Bearer {logged.json()['access_token']}"}

    chg = client.post(
        "/api/v1/auth/me/password",
        headers=headers,
        json={"current_password": new_pwd, "new_password": "SupervisorFinal#2026!"},
    )
    assert chg.status_code == 204


def test_login_rate_limiting_returns_429(client: TestClient) -> None:
    limit = get_settings().login_rate_limit_per_minute
    for _ in range(limit):
        resp = client.post("/api/v1/auth/login", json={"username": "nobody", "password": "BadPassword#1"})
        assert resp.status_code == 401

    throttled = client.post("/api/v1/auth/login", json={"username": "nobody", "password": "BadPassword#1"})
    assert throttled.status_code == 429
    assert throttled.json()["error"]["code"] == "rate_limited"
    assert "Retry-After" in throttled.headers


def test_rbac_matrix_across_all_four_roles(
    client: TestClient,
    admin_headers: dict[str, str],
    analyst_headers: dict[str, str],
    supervisor_headers: dict[str, str],
    auditor_headers: dict[str, str],
    db_session: Session,
) -> None:
    # Admin: can create users, roles, update config, list global sessions
    create_u = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "analista2",
            "email": "analista2@sentinelx.local",
            "full_name": "Segundo Analista SOC",
            "password": "Analista2#2026!",
            "role_ids": [],
        },
    )
    assert create_u.status_code == 201
    assert client.get("/api/v1/admin/sessions", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/roles", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/permissions", headers=admin_headers).status_code == 200

    valid_user_body = {
        "username": "nuevo_op",
        "email": "nuevo_op@sentinelx.local",
        "full_name": "Operador Prueba",
        "password": "Operador#2026!",
        "role_ids": [],
    }
    valid_report_body = {
        "report_type": "executive_summary",
        "format": "pdf",
        "date_from": "2026-11-01T00:00:00Z",
        "date_to": "2026-11-04T23:59:59Z",
    }

    # SOC Analyst: allowed operational writes, denied admin/audit/report generation
    assert client.get("/api/v1/dashboard/summary", headers=analyst_headers).status_code == 200
    assert client.get("/api/v1/events", headers=analyst_headers).status_code == 200
    assert client.post("/api/v1/users", headers=analyst_headers, json=valid_user_body).status_code == 403
    assert client.get("/api/v1/audit/logs", headers=analyst_headers).status_code == 403
    assert (
        client.post("/api/v1/reports/generate", headers=analyst_headers, json=valid_report_body).status_code == 403
    )

    # Supervisor: allowed users:read and reports:generate, denied users:write, correlations:write, audit:read
    assert client.get("/api/v1/users", headers=supervisor_headers).status_code == 200
    assert client.get("/api/v1/reports/types", headers=supervisor_headers).status_code == 200
    assert client.post("/api/v1/users", headers=supervisor_headers, json=valid_user_body).status_code == 403
    assert client.get("/api/v1/audit/logs", headers=supervisor_headers).status_code == 403
    assert client.post("/api/v1/correlations/run", headers=supervisor_headers).status_code == 403

    # Auditor: allowed audit:read and read-only views, denied operational/admin writes
    assert client.get("/api/v1/audit/logs", headers=auditor_headers).status_code == 200
    assert client.get("/api/v1/audit/logs/filters", headers=auditor_headers).status_code == 200
    assert client.get("/api/v1/audit/verify", headers=auditor_headers).status_code == 200
    denied = client.post(
        "/api/v1/events/simulate",
        headers=auditor_headers,
        json={"scenario": "noise", "minutes_ago": 5},
    )
    assert denied.status_code == 403
    err = denied.json()["error"]
    assert err["code"] == "forbidden"
    assert err["details"]["required"] == ["events:write"]

    # Verify access_denied was recorded in audit_logs
    denied_logs = list(
        db_session.execute(select(AuditLog).where(AuditLog.action == "access_denied")).scalars()
    )
    assert len(denied_logs) >= 4
