"""LangChain + Ollama integration tests (live probe/fallback + structured chain validation)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient


@pytest.mark.ollama
def test_ai_status_diagnostic_and_live_or_fallback_analysis(
    client: TestClient, admin_headers: dict[str, str], analyst_headers: dict[str, str]
) -> None:
    # Enable AI in system configuration
    cfg = client.put("/api/v1/config/ai.enabled", headers=admin_headers, json={"value": True})
    assert cfg.status_code == 200

    # Reduce timeout so offline Ollama probe resolves quickly without stalling the test suite
    client.put("/api/v1/config/ai.timeout_seconds", headers=admin_headers, json={"value": 5})

    status_resp = client.get("/api/v1/ai/status", headers=analyst_headers)
    assert status_resp.status_code == 200
    status_body = status_resp.json()
    assert status_body["provider"] == "ollama"
    assert status_body["enabled"] is True
    assert isinstance(status_body["langchain_version"], str)

    # Diagnostic /ai/test endpoint always returns HTTP 200 with structured result (never 500)
    diag = client.post("/api/v1/ai/test", headers=admin_headers, json={"prompt": "Confirma estado SOC en español."})
    assert diag.status_code == 200
    diag_body = diag.json()
    assert isinstance(diag_body["ok"], bool)
    assert diag_body["response"]

    # Create a real multi-source correlation and invoke /correlations/{id}/analyze
    client.post("/api/v1/events/simulate", headers=analyst_headers, json={"scenario": "bruteforce_vpn", "minutes_ago": 5})
    client.post("/api/v1/correlations/run", headers=analyst_headers, json={"window_minutes": 30})
    corr = client.get("/api/v1/correlations", headers=analyst_headers).json()["items"][0]
    corr_detail = client.get(f"/api/v1/correlations/{corr['id']}", headers=analyst_headers).json()
    valid_ids = {e["id"] for e in corr_detail["events"]}

    reanalyzed = client.post(f"/api/v1/correlations/{corr['id']}/analyze", headers=analyst_headers)
    assert reanalyzed.status_code == 200
    ai_out = reanalyzed.json()
    if status_body["reachable"] and status_body["model"] in status_body["available_models"]:
        assert ai_out["status"] in ("success", "fallback")
    else:
        assert ai_out["provider"] == "deterministic"
        assert ai_out["status"] == "fallback"
    assert ai_out["narrative"]
    for fact in ai_out["observed_facts"]:
        assert set(fact["event_ids"]).issubset(valid_ids)


@pytest.mark.ollama
def test_langchain_ollama_pipeline_persists_grounded_llm_output_and_strips_hallucinations(
    client: TestClient,
    admin_headers: dict[str, str],
    analyst_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify the full ChatOllama LangChain invocation path when Ollama returns JSON with mixed real/fake IDs."""
    from langchain_core.runnables import RunnableLambda

    from app.services.ai import analyzer

    client.put("/api/v1/config/ai.enabled", headers=admin_headers, json={"value": True})
    client.post("/api/v1/events/simulate", headers=analyst_headers, json={"scenario": "bruteforce_vpn", "minutes_ago": 5})

    # Seed correlation first, then re-analyze through mocked ChatOllama returning a realistic LLM response
    client.post("/api/v1/correlations/run", headers=analyst_headers, json={"window_minutes": 30})
    corr_id = client.get("/api/v1/correlations", headers=analyst_headers).json()["items"][0]["id"]
    corr_detail = client.get(f"/api/v1/correlations/{corr_id}", headers=analyst_headers).json()
    real_ids = sorted(e["id"] for e in corr_detail["events"])

    def _fake_chat_ollama(**_kwargs: object) -> RunnableLambda:
        def _invoke(_prompt_val: object) -> SimpleNamespace:
            payload = {
                "observed_facts": [
                    {
                        "statement": "Múltiples intentos fallidos en Active Directory seguidos de acceso VPN.",
                        "event_ids": [real_ids[0], real_ids[-1], 999999],
                    }
                ],
                "inferences": [
                    {"statement": "Probable compromiso de credenciales por fuerza bruta.", "confidence": "high"}
                ],
                "attack_patterns": [
                    {"technique_id": "T1110", "name": "Brute Force", "evidence_event_ids": [real_ids[0], 888888]}
                ],
                "risk_classification": "high",
                "recommendations": ["Restablecer contraseña de la cuenta afectada y revocar sesiones VPN."],
                "narrative": "El usuario presentó fallos repetidos en directorio activo seguidos de conexión VPN exitosa.",
            }
            return SimpleNamespace(content=json.dumps(payload, ensure_ascii=False))

        return RunnableLambda(_invoke)

    monkeypatch.setattr(analyzer, "ChatOllama", _fake_chat_ollama)

    resp = client.post(f"/api/v1/correlations/{corr_id}/analyze", headers=analyst_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["provider"] == "ollama"
    assert body["status"] == "success"
    assert body["observed_facts"][0]["event_ids"] == [real_ids[0], real_ids[-1]]
    assert 999999 not in body["observed_facts"][0]["event_ids"]
    assert body["attack_patterns"][0]["evidence_event_ids"] == [real_ids[0]]

    history = client.get(f"/api/v1/ai/analyses?correlation_id={corr_id}", headers=analyst_headers).json()
    assert history["total"] >= 2
