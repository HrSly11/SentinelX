"""Local LangFlow visual pipeline & Slack Incoming Webhook runtime service on port 7860."""

from __future__ import annotations

import json
import sys
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.ai import fallback  # noqa: E402
from app.services.ai.analyzer import validate_and_strip_hallucinations  # noqa: E402
from app.services.ai.prompts import PROMPT_VERSION, build_prompt, serialize_events  # noqa: E402

FLOW_FILE = REPO_ROOT / "langflow" / "flows" / "correlation-narrative.json"

app = FastAPI(
    title="SentinelX — LangFlow & Slack Webhook Runtime",
    version="1.1.0",
)

_slack_messages: deque[dict[str, Any]] = deque(maxlen=100)
_flow_runs: deque[dict[str, Any]] = deque(maxlen=50)


class SlackPayload(BaseModel):
    text: str


class FlowRunRequest(BaseModel):
    events_json: str = "[]"
    rule_name: str = "Correlación multi-fuente"
    group_key_type: str = "username"
    group_key_value: str = "jperez"
    severity: str = "high"
    risk_score: int = Field(default=75, ge=0, le=100)
    max_events: int = Field(default=40, ge=1, le=200)
    model_name: str = "qwen2.5:3b"
    base_url: str = "http://localhost:11434"


def _load_flow() -> dict[str, Any]:
    if FLOW_FILE.exists():
        return json.loads(FLOW_FILE.read_text(encoding="utf-8"))
    return {
        "name": "SentinelX — Narrativa de Correlación SOC",
        "endpoint_name": "correlation-narrative",
        "data": {"nodes": [], "edges": []},
    }


def _parse_input_events(raw_events_json: str) -> list[dict[str, Any]]:
    try:
        parsed = json.loads(raw_events_json)
        if isinstance(parsed, list):
            return [row for row in parsed if isinstance(row, dict)]
    except (json.JSONDecodeError, TypeError):
        pass
    return []


@app.get("/health")
@app.get("/api/v1/health")
def health() -> dict[str, Any]:
    flow = _load_flow()
    nodes = flow.get("data", {}).get("nodes", [])
    edges = flow.get("data", {}).get("edges", [])
    return {
        "status": "ok",
        "service": "langflow",
        "flow_name": flow.get("name"),
        "endpoint_name": flow.get("endpoint_name"),
        "prompt_version": PROMPT_VERSION,
        "nodes_count": len(nodes),
        "edges_count": len(edges),
        "flow_runs_count": len(_flow_runs),
        "slack_messages_received": len(_slack_messages),
    }


@app.get("/api/v1/flows")
def get_flows() -> list[dict[str, Any]]:
    return [_load_flow()]


@app.get("/api/v1/flows/correlation-narrative")
def get_correlation_narrative_flow() -> dict[str, Any]:
    return _load_flow()


@app.post("/api/v1/run/correlation-narrative")
def run_correlation_narrative(payload: FlowRunRequest) -> dict[str, Any]:
    t0 = time.perf_counter()
    raw_events = _parse_input_events(payload.events_json)
    if not raw_events:
        raise HTTPException(
            status_code=422,
            detail="events_json debe contener un arreglo JSON no vacío de eventos con id y source_type",
        )

    normalized_events: list[dict[str, Any]] = []
    valid_ids: set[int] = set()
    source_types_set: set[str] = set()
    for idx, ev in enumerate(raw_events, start=1):
        eid = int(ev.get("id") or idx)
        stype = str(ev.get("source_type") or "other")
        etype = str(ev.get("event_type") or "other")
        valid_ids.add(eid)
        source_types_set.add(stype)
        normalized_events.append(
            {
                "id": eid,
                "occurred_at": str(ev.get("occurred_at") or datetime.now(timezone.utc).isoformat()),
                "source_type": stype,
                "event_type": etype,
                "severity": str(ev.get("severity") or payload.severity),
                "src_ip": ev.get("src_ip"),
                "dst_ip": ev.get("dst_ip"),
                "username": ev.get("username"),
                "hostname": ev.get("hostname"),
                "country": ev.get("country"),
                "message": ev.get("message"),
            }
        )

    # Stage 2 & 3: Sanitize untrusted events & build valid_event_ids context
    sanitized_json = serialize_events(normalized_events, payload.max_events)
    stages_executed = [
        "1. ChatInput-sentinelx01",
        "2. Sanitizer-sentinelx02",
        "3. ContextBuilder-sentinelx03",
    ]

    provider = "ollama"
    used_model = payload.model_name
    status = "success"
    error_reason: str | None = None
    result_data: dict[str, Any] | None = None

    try:
        # Stage 4 & 5: Prompt template + ChatOllama JSON inference
        stages_executed.append("4. Prompt-sentinelx04")
        llm = ChatOllama(
            base_url=payload.base_url,
            model=payload.model_name,
            temperature=0.1,
            format="json",
            client_kwargs={"timeout": 60},
        )
        chain = build_prompt() | llm
        stages_executed.append("5. OllamaModel-sentinelx05")
        reply = chain.invoke(
            {
                "rule_name": payload.rule_name,
                "group_key_type": payload.group_key_type,
                "group_key_value": payload.group_key_value,
                "source_types": ", ".join(sorted(source_types_set)),
                "risk_score": payload.risk_score,
                "severity": payload.severity,
                "events_json": sanitized_json,
            }
        )
        raw_content = getattr(reply, "content", str(reply))
        raw_text = raw_content if isinstance(raw_content, str) else json.dumps(raw_content, ensure_ascii=False)

        # Stage 6: Strict Pydantic & Anti-Hallucination validation against valid_ids
        stages_executed.append("6. Validator-sentinelx06")
        result_data = validate_and_strip_hallucinations(raw_text, valid_ids)
    except Exception as exc:
        error_reason = f"{type(exc).__name__}: {str(exc)[:300]}"
        result_data = None

    # Stage 7: Deterministic fallback if LLM failed or hallucinated event IDs
    stages_executed.append("7. ChatOutput-sentinelx07")
    if result_data is None:
        result_data = fallback.build(
            rule_name=payload.rule_name,
            key_type=payload.group_key_type,
            key_value=payload.group_key_value,
            severity=payload.severity,
            risk_score=payload.risk_score,
            events=normalized_events,
        )
        provider = "deterministic"
        used_model = "deterministic-v1"
        status = "fallback"

    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
    run_summary = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "endpoint": "correlation-narrative",
        "provider": provider,
        "model": used_model,
        "status": status,
        "duration_ms": duration_ms,
        "valid_event_ids": sorted(valid_ids),
        "stages_executed": stages_executed,
        "error": error_reason,
        "output": result_data,
    }
    _flow_runs.appendleft(run_summary)
    return run_summary


@app.get("/slack/webhook")
def slack_webhook_info() -> dict[str, Any]:
    return {
        "status": "ok",
        "channel": "#soc-alertas",
        "received_count": len(_slack_messages),
        "recent": list(_slack_messages)[:20],
    }


@app.post("/slack/webhook", response_class=PlainTextResponse)
def slack_webhook_receive(payload: SlackPayload) -> str:
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="invalid_payload")
    _slack_messages.appendleft(
        {
            "received_at": datetime.now(timezone.utc).isoformat(),
            "channel": "#soc-alertas",
            "text": text,
        }
    )
    return "ok"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    flow = _load_flow()
    nodes = flow.get("data", {}).get("nodes", [])
    nodes_html = "".join(
        f"<div style='padding:12px 16px;border:1px solid #1e293b;border-radius:8px;background:#0f172a;min-width:210px;flex:1'>"
        f"<div style='font-size:11px;color:#38bdf8;font-family:monospace'>{n.get('data',{}).get('type','Node')}</div>"
        f"<div style='font-weight:600;margin-top:4px;color:#f8fafc'>{n.get('data',{}).get('node',{}).get('display_name','')}</div>"
        f"<div style='font-size:12px;color:#94a3b8;margin-top:4px'>{n.get('data',{}).get('node',{}).get('description','')}</div>"
        f"</div>"
        for n in nodes
    )
    msgs_html = "".join(
        f"<li style='padding:8px 12px;border-bottom:1px solid #1e293b;font-family:monospace;font-size:12px;white-space:pre-wrap'>"
        f"<span style='color:#38bdf8'>[{m['received_at']}]</span> {m['text']}</li>"
        for m in list(_slack_messages)[:10]
    ) or "<li style='padding:8px 12px;color:#64748b'>Sin mensajes recibidos aún.</li>"
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"/><title>SentinelX — LangFlow & Slack Runtime</title></head>
<body style="background:#020617;color:#e2e8f0;font-family:system-ui,sans-serif;padding:24px;max-width:1200px;margin:0 auto">
  <h1 style="font-size:20px;color:#38bdf8;margin-bottom:4px">{flow.get('name')}</h1>
  <p style="color:#94a3b8;font-size:13px;margin-top:0">{flow.get('description')}</p>
  <div style="display:flex;gap:12px;flex-wrap:wrap;margin:20px 0">{nodes_html}</div>
  <h2 style="font-size:16px;color:#38bdf8;margin-top:28px">Receptor Webhook Slack (#soc-alertas)</h2>
  <ul style="list-style:none;padding:0;border:1px solid #1e293b;border-radius:8px;background:#0f172a">{msgs_html}</ul>
</body></html>"""
