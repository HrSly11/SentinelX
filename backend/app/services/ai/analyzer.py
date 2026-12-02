"""LangChain + Ollama correlation narrative analyzer with strict anti-hallucination validation."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Literal

import httpx
import langchain_core
from langchain_core.runnables import RunnableLambda, RunnableSequence
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import SEVERITIES, Severity
from app.models import AiAnalysis, EventCorrelation, SecurityEvent
from app.repositories.base import paginate
from app.schemas.correlations import AiStatusLangflow, AiStatusOut, AiTestResult
from app.services import audit, config_service
from app.services.ai import fallback
from app.services.ai.prompts import PROMPT_VERSION, build_prompt, serialize_events
from app.services.audit import SYSTEM_ACTOR, Actor

logger = logging.getLogger("sentinelx.ai")

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


class _RawFact(BaseModel):
    statement: str = Field(min_length=1, max_length=1500)
    event_ids: list[int] = Field(default_factory=list)


class _RawInference(BaseModel):
    statement: str = Field(min_length=1, max_length=1500)
    confidence: Literal["low", "medium", "high"] = "medium"

    @field_validator("confidence", mode="before")
    @classmethod
    def _norm_conf(cls, value: Any) -> str:
        text = str(value or "medium").strip().lower()
        mapping = {"baja": "low", "media": "medium", "alta": "high"}
        text = mapping.get(text, text)
        return text if text in ("low", "medium", "high") else "medium"


class _RawPattern(BaseModel):
    technique_id: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=200)
    evidence_event_ids: list[int] = Field(default_factory=list)


class _RawLlmOutput(BaseModel):
    observed_facts: list[_RawFact] = Field(default_factory=list)
    inferences: list[_RawInference] = Field(default_factory=list)
    attack_patterns: list[_RawPattern] = Field(default_factory=list)
    risk_classification: Severity = Severity.MEDIUM
    recommendations: list[str] = Field(default_factory=list)
    narrative: str = Field(min_length=1, max_length=6000)

    @field_validator("risk_classification", mode="before")
    @classmethod
    def _norm_risk(cls, value: Any) -> str:
        text = str(value or "medium").strip().lower()
        mapping = {"informativa": "info", "baja": "low", "media": "medium", "alta": "high", "critica": "critical",
                   "crítica": "critical"}
        text = mapping.get(text, text)
        if text not in SEVERITIES:
            raise ValueError(f"Clasificación de riesgo inválida: {text}")
        return text


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract a JSON object from LLM text, even when wrapped in Markdown code fences."""
    if not raw_text or not raw_text.strip():
        raise ValueError("Respuesta vacía del modelo")
    text = raw_text.strip()
    fenced = _FENCE_RE.search(text)
    if fenced:
        text = fenced.group(1).strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start:end + 1]
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("No se encontró un objeto JSON válido en la respuesta del modelo")


def validate_and_strip_hallucinations(raw_text: str, valid_event_ids: set[int]) -> dict[str, Any]:
    """Validate the LLM JSON payload and strip any hallucinated event IDs.

    Observed facts whose ``event_ids`` become empty after filtering against ``valid_event_ids``
    are discarded. Raises ``ValueError`` if no grounded facts or narrative remain.
    """
    payload_dict = extract_json_object(raw_text)
    parsed = _RawLlmOutput.model_validate(payload_dict)

    clean_facts: list[dict[str, Any]] = []
    for fact in parsed.observed_facts:
        grounded_ids = sorted({eid for eid in fact.event_ids if eid in valid_event_ids})
        stmt = fact.statement.strip()
        if grounded_ids and stmt:
            clean_facts.append({"statement": stmt, "event_ids": grounded_ids})

    clean_patterns: list[dict[str, Any]] = []
    for pat in parsed.attack_patterns:
        grounded_ids = sorted({eid for eid in pat.evidence_event_ids if eid in valid_event_ids})
        if grounded_ids and pat.technique_id.strip() and pat.name.strip():
            clean_patterns.append({
                "technique_id": pat.technique_id.strip(),
                "name": pat.name.strip(),
                "evidence_event_ids": grounded_ids,
            })

    clean_inferences = [
        {"statement": inf.statement.strip(), "confidence": inf.confidence}
        for inf in parsed.inferences if inf.statement.strip()
    ]
    clean_recs = [r.strip() for r in parsed.recommendations if isinstance(r, str) and r.strip()][:10]
    narrative = parsed.narrative.strip()

    if not clean_facts or not narrative:
        raise ValueError("La respuesta del LLM no contiene hechos sustentados en eventos reales o narrativa válida")

    if not clean_inferences:
        clean_inferences = [{"statement": "Se requiere validación del analista sobre la actividad correlacionada.",
                             "confidence": "low"}]
    if not clean_recs:
        clean_recs = ["Verificar los eventos asociados y documentar los hallazgos en la alerta."]

    return {
        "observed_facts": clean_facts,
        "inferences": clean_inferences,
        "attack_patterns": clean_patterns,
        "risk_classification": parsed.risk_classification.value,
        "recommendations": clean_recs,
        "narrative": narrative,
    }


def _events_to_dicts(events: list[SecurityEvent]) -> list[dict[str, Any]]:
    """Project ORM events into plain dictionaries for prompts and fallback."""
    return [
        {
            "id": e.id,
            "occurred_at": e.occurred_at.isoformat(),
            "source_type": e.source.source_type if e.source else "other",
            "event_type": e.event_type,
            "severity": e.severity,
            "src_ip": str(e.src_ip) if e.src_ip else None,
            "dst_ip": str(e.dst_ip) if e.dst_ip else None,
            "username": e.username,
            "hostname": e.hostname,
            "country": e.country,
            "message": e.message,
        }
        for e in events
    ]


def build_ai_audit_kwargs(analysis: AiAnalysis, actor: Actor = SYSTEM_ACTOR) -> dict[str, Any]:
    """Build keyword arguments for ``audit.record`` corresponding to ``analysis``."""
    return {
        "module": "ai",
        "action": "ai_analysis",
        "actor": actor,
        "entity_type": "correlation",
        "entity_id": analysis.correlation_id,
        "details": {
            "analysis_id": analysis.id,
            "provider": analysis.provider,
            "model": analysis.model,
            "status": analysis.status,
        },
    }


def build_correlation_chain(
    llm: Any,
    valid_ids: set[int],
    max_events: int,
    raw_collector: list[str] | None = None,
) -> RunnableSequence:
    """Build a 4-stage LangChain LCEL pipeline:
    1. Sanitize & serialize untrusted event payload (`RunnableLambda`)
    2. Render system + human prompt with <<<EVENTS_JSON>>> delimiters (`ChatPromptTemplate`)
    3. Invoke local Ollama model in JSON mode (`ChatOllama`)
    4. Parse JSON & strip hallucinated event IDs (`RunnableLambda`)
    """

    def _prepare_prompt_inputs(ctx: dict[str, Any]) -> dict[str, Any]:
        events_list = ctx.get("events") or []
        return {
            "rule_name": ctx.get("rule_name", "Correlación multi-fuente"),
            "group_key_type": ctx.get("group_key_type", ""),
            "group_key_value": ctx.get("group_key_value", ""),
            "source_types": ctx.get("source_types", ""),
            "risk_score": ctx.get("risk_score", 0),
            "severity": ctx.get("severity", "medium"),
            "events_json": serialize_events(events_list, max_events),
        }

    def _parse_and_validate_output(msg: Any) -> dict[str, Any]:
        content = getattr(msg, "content", msg)
        raw_text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
        if raw_collector is not None:
            raw_collector.append(raw_text)
        return validate_and_strip_hallucinations(raw_text, valid_ids)

    return (
        RunnableLambda(_prepare_prompt_inputs)
        | build_prompt()
        | llm
        | RunnableLambda(_parse_and_validate_output)
    )


def analyze_correlation(
    db: Session,
    corr: EventCorrelation,
    actor: Actor = SYSTEM_ACTOR,
    record_audit: bool = True,
) -> AiAnalysis:
    """Run the LangChain + Ollama chain on ``corr``, falling back deterministically if unavailable."""
    settings = get_settings()
    ai_enabled = bool(config_service.get_value(db, "ai.enabled"))
    model_name = str(config_service.get_value(db, "ai.model") or settings.ollama_model)
    temperature = float(config_service.get_value(db, "ai.temperature") or 0.1)
    timeout = int(config_service.get_value(db, "ai.timeout_seconds") or 120)
    max_events = int(config_service.get_value(db, "ai.max_events_per_prompt") or 40)

    rule_name = corr.rule.name if corr.rule else "Correlación multi-fuente"
    events_payload = _events_to_dicts(corr.events)
    valid_ids = {e.id for e in corr.events}

    t0 = time.perf_counter()
    raw_response: str | None = None
    error_reason: str | None = None
    provider = "ollama"
    used_model = model_name
    status = "success"
    result_data: dict[str, Any] | None = None

    if not ai_enabled:
        error_reason = "Análisis con LLM deshabilitado en la configuración"
    elif not events_payload:
        error_reason = "La correlación no contiene eventos para analizar"
    else:
        raw_collector: list[str] = []
        try:
            llm = ChatOllama(
                base_url=settings.ollama_base_url,
                model=model_name,
                temperature=temperature,
                format="json",
                client_kwargs={"timeout": timeout},
            )
            chain = build_correlation_chain(
                llm=llm,
                valid_ids=valid_ids,
                max_events=max_events,
                raw_collector=raw_collector,
            )
            result_data = chain.invoke({
                "rule_name": rule_name,
                "group_key_type": corr.group_key_type,
                "group_key_value": corr.group_key_value,
                "source_types": ", ".join(corr.source_types or []),
                "risk_score": corr.risk_score,
                "severity": corr.severity,
                "events": events_payload,
            })
            if raw_collector:
                raw_response = raw_collector[-1]
        except (ValidationError, ValueError, httpx.HTTPError, OSError, RuntimeError, Exception) as exc:
            if raw_collector:
                raw_response = raw_collector[-1]
            error_reason = f"{type(exc).__name__}: {str(exc)[:400]}"
            logger.warning("ai_analysis_fallback", extra={"correlation_id": corr.id, "reason": error_reason})

    if result_data is None:
        result_data = fallback.build(
            rule_name=corr.rule.name if corr.rule else None,
            key_type=corr.group_key_type,
            key_value=corr.group_key_value,
            severity=corr.severity,
            risk_score=corr.risk_score,
            events=events_payload,
        )
        provider = "deterministic"
        used_model = "deterministic-v1"
        status = "fallback"

    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
    analysis = AiAnalysis(
        correlation_id=corr.id,
        provider=provider,
        model=used_model,
        prompt_version=PROMPT_VERSION,
        status=status,
        observed_facts=result_data["observed_facts"],
        inferences=result_data["inferences"],
        attack_patterns=result_data["attack_patterns"],
        risk_classification=result_data["risk_classification"],
        recommendations=result_data["recommendations"],
        narrative=result_data["narrative"],
        raw_response=raw_response,
        duration_ms=duration_ms,
        error=error_reason,
    )
    db.add(analysis)
    corr.narrative = analysis.narrative
    db.flush()

    if record_audit:
        audit.record(db, **build_ai_audit_kwargs(analysis, actor=actor))
    return analysis


def list_analyses(db: Session, correlation_id: int | None, page: int, page_size: int) -> tuple[list[AiAnalysis], int]:
    """Paginated AI analysis history."""
    stmt = select(AiAnalysis)
    if correlation_id is not None:
        stmt = stmt.where(AiAnalysis.correlation_id == correlation_id)
    return paginate(db, stmt.order_by(AiAnalysis.id.desc()), page, page_size)


def get_ai_status(db: Session) -> AiStatusOut:
    """Inspect Ollama reachability, installed models, LangChain version and optional LangFlow."""
    settings = get_settings()
    enabled = bool(config_service.get_value(db, "ai.enabled"))
    model = str(config_service.get_value(db, "ai.model") or settings.ollama_model)
    base_url = settings.ollama_base_url.rstrip("/")

    reachable = False
    available_models: list[str] = []
    try:
        resp = httpx.get(f"{base_url}/api/tags", timeout=3.0)
        if resp.status_code == 200:
            reachable = True
            body = resp.json()
            available_models = [str(m.get("name")) for m in body.get("models", []) if m.get("name")]
    except (httpx.HTTPError, ValueError, OSError):
        reachable = False

    lf_raw = settings.langflow_base_url.strip()
    lf_configured = bool(lf_raw)
    lf_reachable = False
    if lf_configured:
        try:
            lf_resp = httpx.get(f"{lf_raw.rstrip('/')}/health", timeout=3.0)
            lf_reachable = lf_resp.status_code < 500
        except (httpx.HTTPError, OSError):
            lf_reachable = False

    return AiStatusOut(
        enabled=enabled,
        provider="ollama",
        base_url=settings.ollama_base_url,
        model=model,
        reachable=reachable,
        available_models=available_models,
        langchain_version=langchain_core.__version__,
        langflow=AiStatusLangflow(configured=lf_configured, url=lf_raw or None, reachable=lf_reachable),
    )


def test_ai(db: Session, prompt: str | None, actor: Actor) -> AiTestResult:
    """Send a diagnostic prompt to Ollama through LangChain."""
    settings = get_settings()
    model = str(config_service.get_value(db, "ai.model") or settings.ollama_model)
    timeout = min(int(config_service.get_value(db, "ai.timeout_seconds") or 60), 60)
    text = (prompt or "").strip() or (
        "Responde en una sola oración en español confirmando que el motor de análisis SOC está operativo."
    )
    t0 = time.perf_counter()
    ok = False
    try:
        llm = ChatOllama(
            base_url=settings.ollama_base_url,
            model=model,
            temperature=0.1,
            client_kwargs={"timeout": timeout},
        )
        reply = llm.invoke(text)
        content = getattr(reply, "content", reply)
        response_text = (content if isinstance(content, str) else str(content)).strip()
        ok = bool(response_text)
    except Exception as exc:
        response_text = f"No fue posible completar la prueba con Ollama: {str(exc)[:300]}"

    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
    audit.record(
        db,
        module="ai",
        action="test",
        actor=actor,
        result="success" if ok else "failure",
        details={"model": model, "duration_ms": duration_ms},
    )
    return AiTestResult(ok=ok, model=model, response=response_text, duration_ms=duration_ms)
