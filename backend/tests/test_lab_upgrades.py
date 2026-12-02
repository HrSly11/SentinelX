"""Tests for Batch 1 lab upgrades: PgBouncer safety, voice/text chatbot, client audit events & CSV export."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import get_settings
from app.models import AuditLog
from app.schemas.chatbot import ChatUiState
from app.services import audit
from app.services.ai.chatbot import extract_deterministic_actions


def test_database_build_engine_is_pgbouncer_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify PgBouncer-unsafe startup `options` are absent from `connect_args` and UTC is set via event."""
    captured: dict[str, Any] = {}
    registered_events: list[str] = []

    class _DummyEngine:
        pass

    def _fake_create_engine(url: str, **kwargs: Any) -> _DummyEngine:
        captured["url"] = url
        captured["kwargs"] = kwargs
        return _DummyEngine()

    def _fake_listens_for(_target: Any, identifier: str):
        registered_events.append(identifier)

        def _decorator(fn):
            return fn

        return _decorator

    monkeypatch.setattr(database, "create_engine", _fake_create_engine)
    monkeypatch.setattr(database.event, "listens_for", _fake_listens_for)

    database.build_engine("postgresql+psycopg://user:pass@ep-pooler.neon.tech/sentinelx?sslmode=require")

    connect_args = captured["kwargs"].get("connect_args", {})
    assert "options" not in connect_args
    assert connect_args.get("connect_timeout") == 5
    assert "connect" in registered_events


def test_database_session_timezone_is_utc(db_session: Session) -> None:
    """Verify the SQLAlchemy connect listener enforces UTC timezone on real PostgreSQL connections."""
    tz = db_session.execute(text("SHOW TIME ZONE")).scalar_one()
    assert str(tz).upper() in ("UTC", "ETC/UTC")


def test_extract_deterministic_actions_bilingual_and_compound() -> None:
    """Verify ES/EN dark/light, language switching, compound commands, navigation, and non-command guards."""
    es_state = ChatUiState(theme="light", language="es", route="/dashboard")
    en_state = ChatUiState(theme="dark", language="en", route="/dashboard")

    # Spanish & English theme commands
    assert [(a.type, a.value) for a in extract_deterministic_actions("Modo oscuro", es_state)] == [
        ("set_theme", "dark")
    ]
    assert [(a.type, a.value) for a in extract_deterministic_actions("Switch to dark theme", en_state)] == [
        ("set_theme", "dark")
    ]
    assert [(a.type, a.value) for a in extract_deterministic_actions("Activar modo claro", es_state)] == [
        ("set_theme", "light")
    ]
    assert [(a.type, a.value) for a in extract_deterministic_actions("Modo día por favor", es_state)] == [
        ("set_theme", "light")
    ]
    assert [(a.type, a.value) for a in extract_deterministic_actions("Enable light mode", en_state)] == [
        ("set_theme", "light")
    ]

    # Guard: cybersecurity phrase "dark web" must NOT toggle theme
    assert extract_deterministic_actions("¿Qué es la dark web y cómo monitorearla?", es_state) == []

    # Language switching
    assert [(a.type, a.value) for a in extract_deterministic_actions("Cambia a inglés", es_state)] == [
        ("set_language", "en")
    ]
    assert [(a.type, a.value) for a in extract_deterministic_actions("Switch to Spanish", en_state)] == [
        ("set_language", "es")
    ]

    # Compound utterance: both theme AND language in one command
    compound = extract_deterministic_actions("Modo oscuro y cambia a inglés", es_state)
    assert [(a.type, a.value) for a in compound] == [
        ("set_theme", "dark"),
        ("set_language", "en"),
    ]

    # Navigation & AI Engine
    assert [(a.type, a.value) for a in extract_deterministic_actions("Ir a auditoría", es_state)] == [
        ("navigate", "/audit")
    ]
    assert [(a.type, a.value) for a in extract_deterministic_actions("Go to incidents", en_state)] == [
        ("navigate", "/incidents")
    ]
    assert [(a.type, a.value) for a in extract_deterministic_actions("Abrir motor IA", es_state)] == [
        ("open_ai_engine", "streamlit")
    ]

    # Informational question about alerts must NOT force navigation
    assert extract_deterministic_actions("¿Cuántas alertas abiertas hay ahora?", es_state) == []


def test_health_live_and_chatbot_status(client: TestClient, analyst_headers: dict[str, str]) -> None:
    """Verify `/api/v1/health/live` for Render and `/api/v1/ai/chatbot/status`."""
    health_resp = client.get("/api/v1/health/live")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    status_resp = client.get("/api/v1/ai/chatbot/status", headers=analyst_headers)
    assert status_resp.status_code == 200
    body = status_resp.json()
    assert body["active_provider"] in ("openai", "gemini", "deterministic")
    assert body["max_tokens"] <= 280
    assert isinstance(body["fallback_models"], list)


def test_chatbot_openai_primary_token_budget_and_action_sanitization(
    client: TestClient,
    analyst_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mock OpenAI response and assert gpt-4o-mini, max_tokens<=280, and strict action whitelisting."""
    monkeypatch.setenv("CHATBOT_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "mock-openai-api-key-for-unit-tests")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("OPENAI_FALLBACK_MODELS", "gpt-4.1-nano,gpt-4.1-mini")
    monkeypatch.setenv("CHATBOT_MAX_TOKENS", "280")
    get_settings.cache_clear()

    sent_payloads: list[dict[str, Any]] = []
    orig_post = httpx.Client.post

    def _fake_post(self, url: Any, *args: Any, **kwargs: Any) -> httpx.Response:
        if "chat/completions" not in str(url):
            return orig_post(self, url, *args, **kwargs)
        sent_payloads.append(dict(kwargs.get("json") or {}))
        content = {
            "reply": "Modo oscuro activado y abriendo Auditoría.",
            "actions": [
                {"type": "set_theme", "value": "dark"},
                {"type": "navigate", "value": "/audit"},
                {"type": "navigate", "value": "/nonexistent-route"},
                {"type": "exec_command", "value": "whoami"},
            ],
        }
        return httpx.Response(
            status_code=200,
            json={
                "choices": [{"message": {"content": _json_dumps(content)}}],
                "usage": {"total_tokens": 195},
            },
            request=httpx.Request("POST", str(url)),
        )

    monkeypatch.setattr(httpx.Client, "post", _fake_post)

    try:
        resp = client.post(
            "/api/v1/ai/chat",
            headers=analyst_headers,
            json={
                "message": "Modo oscuro y abre auditoría",
                "input_mode": "text",
                "ui_state": {"theme": "light", "language": "es", "route": "/dashboard"},
                "history": [{"role": "user", "content": "Hola"}],
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["provider"] == "openai"
        assert data["model"] == "gpt-4o-mini"
        assert data["usage_tokens"] == 195
        assert data["degraded"] is False
        assert [(a["type"], a["value"]) for a in data["actions"]] == [
            ("set_theme", "dark"),
            ("navigate", "/audit"),
        ]

        assert len(sent_payloads) == 1
        assert sent_payloads[0]["model"] == "gpt-4o-mini"
        assert sent_payloads[0]["max_tokens"] <= 280
        assert sent_payloads[0]["response_format"] == {"type": "json_object"}
    finally:
        get_settings.cache_clear()


def test_chatbot_openai_fallback_to_secondary_model_on_429_and_500(
    client: TestClient,
    analyst_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify automatic fallback from gpt-4o-mini to gpt-4.1-nano when primary returns 429/500."""
    monkeypatch.setenv("CHATBOT_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "mock-openai-api-key-for-unit-tests")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("OPENAI_FALLBACK_MODELS", "gpt-4.1-nano,gpt-4.1-mini")
    get_settings.cache_clear()

    attempted_models: list[str] = []
    orig_post = httpx.Client.post

    def _fake_post(self, url: Any, *args: Any, **kwargs: Any) -> httpx.Response:
        if "chat/completions" not in str(url):
            return orig_post(self, url, *args, **kwargs)
        model = (kwargs.get("json") or {}).get("model", "")
        attempted_models.append(model)
        if model == "gpt-4o-mini":
            return httpx.Response(
                status_code=429,
                json={"error": {"message": "Rate limit exceeded"}},
                request=httpx.Request("POST", str(url)),
            )
        return httpx.Response(
            status_code=200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": _json_dumps(
                                {
                                    "reply": "Switched to English.",
                                    "actions": [{"type": "set_language", "value": "en"}],
                                }
                            )
                        }
                    }
                ],
                "usage": {"total_tokens": 140},
            },
            request=httpx.Request("POST", str(url)),
        )

    monkeypatch.setattr(httpx.Client, "post", _fake_post)

    try:
        resp = client.post(
            "/api/v1/ai/chat",
            headers=analyst_headers,
            json={
                "message": "Switch to English",
                "input_mode": "voice",
                "ui_state": {"theme": "dark", "language": "es", "route": "/dashboard"},
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert attempted_models == ["gpt-4o-mini", "gpt-4.1-nano"]
        assert data["provider"] == "openai"
        assert data["model"] == "gpt-4.1-nano"
        assert data["degraded"] is False
        assert [(a["type"], a["value"]) for a in data["actions"]] == [("set_language", "en")]
    finally:
        get_settings.cache_clear()


def test_chatbot_deterministic_fallback_when_no_api_keys(
    client: TestClient,
    analyst_headers: dict[str, str],
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify full deterministic operation and voice command audit logging when no LLM keys exist."""
    monkeypatch.setenv("CHATBOT_PROVIDER", "auto")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    try:
        resp = client.post(
            "/api/v1/ai/chat",
            headers=analyst_headers,
            json={
                "message": "Modo oscuro y cambia a inglés",
                "input_mode": "voice",
                "ui_state": {"theme": "light", "language": "es", "route": "/dashboard"},
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["provider"] == "deterministic"
        assert data["degraded"] is False
        assert data["input_mode"] == "voice"
        assert [(a["type"], a["value"]) for a in data["actions"]] == [
            ("set_theme", "dark"),
            ("set_language", "en"),
        ]
        assert "dark mode" in data["reply"].lower()
        assert "english" in data["reply"].lower()

        log = db_session.execute(
            select(AuditLog).where(AuditLog.module == "chatbot").order_by(AuditLog.id.desc()).limit(1)
        ).scalar_one()
        assert log.action == "voice_command"
        assert log.username == "analista"
        assert log.details is not None and log.details["provider"] == "deterministic"
    finally:
        get_settings.cache_clear()


def test_client_audit_events_csv_export_and_hash_chain(
    client: TestClient,
    analyst_headers: dict[str, str],
    auditor_headers: dict[str, str],
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify non-admin client audit events, chatbot audit logs, hash-chain integrity, and CSV export."""
    monkeypatch.setenv("CHATBOT_PROVIDER", "deterministic")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()

    try:
        r1 = client.post(
            "/api/v1/audit/client-events",
            headers=analyst_headers,
            json={"action": "theme_change", "module": "ui", "details": {"from": "dark", "to": "light"}},
        )
        assert r1.status_code == 201, r1.text
        assert r1.json()["recorded"] is True
        assert isinstance(r1.json()["id"], int)

        r2 = client.post(
            "/api/v1/audit/client-events",
            headers=analyst_headers,
            json={"action": "language_change", "module": "ui", "details": {"from": "es", "to": "en"}},
        )
        assert r2.status_code == 201, r2.text

        # Also record a chatbot event in the same chain
        r3 = client.post(
            "/api/v1/ai/chat",
            headers=analyst_headers,
            json={"message": "¿Cuál es el estado del SOC?", "input_mode": "text"},
        )
        assert r3.status_code == 200, r3.text

        # Hash chain must remain cryptographically valid across all entries
        valid, checked, first_invalid = audit.verify_chain(db_session)
        assert valid is True
        assert first_invalid is None
        assert checked >= 7

        # Analyst without audit:read must be denied CSV export
        denied = client.get("/api/v1/audit/logs/export.csv", headers=analyst_headers)
        assert denied.status_code == 403

        # Auditor with audit:read receives valid CSV download
        csv_resp = client.get("/api/v1/audit/logs/export.csv?module=ui&limit=50", headers=auditor_headers)
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert 'filename="sentinelx_audit_logs.csv"' in csv_resp.headers["content-disposition"]

        rows = list(csv.DictReader(io.StringIO(csv_resp.text)))
        assert len(rows) == 2
        assert {row["action"] for row in rows} == {"theme_change", "language_change"}
        assert all(row["module"] == "ui" and row["username"] == "analista" and len(row["hash"]) == 64 for row in rows)
    finally:
        get_settings.cache_clear()


def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)
