"""Cost-optimized OpenAI / Gemini / deterministic voice+text SOC command chatbot."""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import Alert, EventCorrelation, Incident, SecurityEvent
from app.schemas.chatbot import (
    ChatAction,
    ChatbotStatusResponse,
    ChatRequest,
    ChatResponse,
    ChatUiState,
)
from app.services import audit
from app.services.audit import Actor

logger = logging.getLogger("sentinelx.chatbot")

DETERMINISTIC_MODEL_NAME = "sentinelx-deterministic-v1"

ALLOWED_ROUTES: dict[str, tuple[str, str]] = {
    "/dashboard": ("Dashboard SOC", "SOC Dashboard"),
    "/events": ("Eventos de Seguridad", "Security Events"),
    "/correlations": ("Correlaciones", "Correlations"),
    "/rules": ("Reglas de Correlación", "Correlation Rules"),
    "/alerts": ("Alertas", "Alerts"),
    "/incidents": ("Incidentes", "Incidents"),
    "/ai": ("Mesa de Trabajo IA", "AI Workbench"),
    "/iocs": ("Indicadores (IoCs)", "Indicators (IoCs)"),
    "/sources": ("Fuentes de Telemetría", "Telemetry Sources"),
    "/reports": ("Reportes", "Reports"),
    "/users": ("Usuarios", "Users"),
    "/roles": ("Roles y Permisos", "Roles & Permissions"),
    "/audit": ("Bitácora y Auditoría", "Audit Logs"),
    "/sessions": ("Sesiones Activas", "Active Sessions"),
    "/settings": ("Configuración", "Settings"),
    "/health": ("Salud de Servicios", "Service Health"),
    "/notifications": ("Notificaciones", "Notifications"),
    "/profile": ("Perfil", "Profile"),
    "/help": ("Ayuda", "Help"),
}

_DARK_PHRASES = (
    "modo oscuro",
    "tema oscuro",
    "fondo oscuro",
    "dark mode",
    "dark theme",
    "switch to dark",
    "change to dark",
    "set theme to dark",
    "enable dark",
    "activar oscuro",
    "activar tema oscuro",
    "activar modo oscuro",
    "ponlo oscuro",
    "ponlo en oscuro",
    "poner oscuro",
    "poner en oscuro",
    "cambialo a oscuro",
    "cambiar a oscuro",
    "cambia a oscuro",
    "pasalo a oscuro",
    "pasar a oscuro",
    "oscuro por favor",
)

_LIGHT_PHRASES = (
    "modo claro",
    "tema claro",
    "fondo claro",
    "modo dia",
    "tema dia",
    "light mode",
    "light theme",
    "day mode",
    "switch to light",
    "change to light",
    "set theme to light",
    "enable light",
    "activar claro",
    "activar tema claro",
    "activar modo claro",
    "ponlo claro",
    "ponlo en claro",
    "poner claro",
    "poner en claro",
    "cambialo a claro",
    "cambiar a claro",
    "cambia a claro",
    "pasalo a claro",
    "pasar a claro",
    "claro por favor",
)

_EN_PHRASES = (
    "cambia a ingles",
    "cambiar a ingles",
    "cambialo a ingles",
    "en ingles",
    "idioma ingles",
    "idioma a ingles",
    "modo ingles",
    "ponlo en ingles",
    "poner en ingles",
    "pasar a ingles",
    "pasalo a ingles",
    "traduce a ingles",
    "switch to english",
    "change to english",
    "english mode",
    "speak english",
    "set language to english",
    "language english",
    "use english",
    "in english",
)

_ES_PHRASES = (
    "cambia a espanol",
    "cambiar a espanol",
    "cambialo a espanol",
    "en espanol",
    "idioma espanol",
    "idioma a espanol",
    "modo espanol",
    "ponlo en espanol",
    "poner en espanol",
    "pasar a espanol",
    "pasalo a espanol",
    "traduce a espanol",
    "switch to spanish",
    "change to spanish",
    "spanish mode",
    "habla espanol",
    "habla en espanol",
    "speak spanish",
    "set language to spanish",
    "language spanish",
    "use spanish",
    "in spanish",
    "a castellano",
)

_NAV_VERB_RE = re.compile(
    r"\b(?:ir\s+a|ve\s+a|vamos\s+a|llevame|abre|abrir|abrirme|mostrar|muestra|muestrame|ver|"
    r"navegar|navega|entrar|pasa\s+a|pasar\s+a|dirigeme|go\s+to|open|show|navigate|take\s+me|"
    r"view|visit|launch|switch\s+to)\b"
)

_AI_ENGINE_KEYWORDS = (
    "streamlit",
    "motor ia",
    "motor de ia",
    "motor cientifico",
    "ai engine",
    "scientific engine",
    "cybervision",
    "grad-cam",
    "gradcam",
)

_ROUTE_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("/audit", ("auditoria", "bitacora", "audit logs", "audit log", "audit")),
    ("/correlations", ("correlaciones", "correlacion", "correlations", "correlation")),
    ("/rules", ("reglas de correlacion", "reglas", "correlation rules", "rules")),
    ("/incidents", ("incidentes", "incidente", "incidents", "incident")),
    ("/alerts", ("alertas", "alerta", "alerts", "alert")),
    ("/events", ("eventos", "telemetria", "events", "telemetry")),
    ("/ai", ("workbench", "mesa de trabajo ia", "analisis ia", "ai workbench", "modulo ia", "modulo de ia")),
    ("/iocs", ("iocs", "ioc", "indicadores", "threat intel")),
    ("/sources", ("fuentes", "sources", "conectores")),
    ("/reports", ("reportes", "informes", "reports")),
    ("/health", ("salud", "health", "jmeter", "estado de servicios", "service health")),
    ("/users", ("usuarios", "users")),
    ("/roles", ("roles", "permisos", "permissions")),
    ("/sessions", ("sesiones", "sessions")),
    ("/settings", ("configuracion", "ajustes", "settings")),
    ("/notifications", ("notificaciones", "notifications")),
    ("/profile", ("perfil", "profile")),
    ("/help", ("ayuda", "help")),
    ("/dashboard", ("dashboard", "panel principal", "panel", "inicio", "home", "resumen")),
]

_DARK_REGEX = re.compile(
    r"\b(?:modo|tema|fondo|poner|ponlo|activar|cambiar|cambialo|cambia|switch|enable|set|use)\b[^.,;]{0,24}\b(?:oscuro|dark)\b"
    r"|\b(?:oscuro|dark)\s+(?:mode|theme|modo|tema)\b"
)
_LIGHT_REGEX = re.compile(
    r"\b(?:modo|tema|fondo|poner|ponlo|activar|cambiar|cambialo|cambia|switch|enable|set|use)\b[^.,;]{0,24}\b(?:claro|light|dia)\b"
    r"|\b(?:claro|light|day)\s+(?:mode|theme|modo|tema)\b"
)
_EN_REGEX = re.compile(
    r"\b(?:cambia|cambiar|cambialo|pon|poner|ponlo|pasa|pasar|idioma|modo|switch|change|set|use|speak|language)\b[^.,;]{0,28}\b(?:ingles|english)\b"
)
_ES_REGEX = re.compile(
    r"\b(?:cambia|cambiar|cambialo|pon|poner|ponlo|pasa|pasar|idioma|modo|switch|change|set|use|speak|habla|language)\b[^.,;]{0,28}\b(?:espanol|spanish|castellano)\b"
)


def _normalize_text(text: str) -> str:
    """Lowercase text and remove diacritics so ES/EN commands match reliably."""
    decomposed = unicodedata.normalize("NFD", text or "")
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", stripped.lower()).strip()


def _action_label(action_type: str, value: str, lang: str) -> str:
    is_en = lang == "en"
    if action_type == "set_theme":
        if value == "dark":
            return "Dark mode" if is_en else "Modo oscuro"
        return "Light mode" if is_en else "Modo claro"
    if action_type == "set_language":
        if value == "en":
            return "English"
        return "Español" if not is_en else "Spanish"
    if action_type == "open_ai_engine":
        return "Open Scientific AI Engine" if is_en else "Abrir Motor IA Científico"
    if action_type == "navigate":
        es_lbl, en_lbl = ALLOWED_ROUTES.get(value, (value, value))
        return en_lbl if is_en else es_lbl
    return value


def _contains_phrase(norm_text: str, phrases: tuple[str, ...]) -> int:
    """Return last match position if any phrase matches on word boundaries, else -1."""
    best = -1
    for phrase in phrases:
        pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
        for m in re.finditer(pattern, norm_text):
            if m.start() > best:
                best = m.start()
    return best


def _regex_last_pos(norm_text: str, regex: re.Pattern[str]) -> int:
    best = -1
    for m in regex.finditer(norm_text):
        if m.start() > best:
            best = m.start()
    return best


def extract_deterministic_actions(message: str, ui_state: ChatUiState | None = None) -> list[ChatAction]:
    """Deterministically extract theme, language, navigation and AI engine actions (ES/EN)."""
    norm = _normalize_text(message)
    if not norm:
        return []

    current_lang = ui_state.language if ui_state else "es"
    actions: list[ChatAction] = []

    # 1. Theme detection (guard against cybersecurity mentions such as "dark web")
    theme_text = re.sub(r"\bdark\s+web\b", "", norm)
    dark_pos = max(_contains_phrase(theme_text, _DARK_PHRASES), _regex_last_pos(theme_text, _DARK_REGEX))
    light_pos = max(_contains_phrase(theme_text, _LIGHT_PHRASES), _regex_last_pos(theme_text, _LIGHT_REGEX))

    if theme_text in ("oscuro", "dark"):
        dark_pos = max(dark_pos, 0)
    elif theme_text in ("claro", "light"):
        light_pos = max(light_pos, 0)

    if dark_pos >= 0 or light_pos >= 0:
        theme_val = "dark" if dark_pos >= light_pos else "light"
        actions.append(ChatAction(type="set_theme", value=theme_val))

    # 2. Language detection
    en_pos = max(_contains_phrase(norm, _EN_PHRASES), _regex_last_pos(norm, _EN_REGEX))
    es_pos = max(_contains_phrase(norm, _ES_PHRASES), _regex_last_pos(norm, _ES_REGEX))
    if norm in ("english", "ingles"):
        en_pos = max(en_pos, 0)
    elif norm in ("spanish", "espanol"):
        es_pos = max(es_pos, 0)

    target_lang = current_lang
    if en_pos >= 0 or es_pos >= 0:
        lang_val = "en" if en_pos >= es_pos else "es"
        target_lang = lang_val
        actions.append(ChatAction(type="set_language", value=lang_val))

    # 3. Open Streamlit Scientific AI Engine
    has_ai_engine_kw = _contains_phrase(norm, _AI_ENGINE_KEYWORDS) >= 0
    has_nav_verb = bool(_NAV_VERB_RE.search(norm))
    word_count = len(norm.split())
    opened_engine = False
    if has_ai_engine_kw and (has_nav_verb or word_count <= 4):
        actions.append(ChatAction(type="open_ai_engine", value="streamlit"))
        opened_engine = True

    # 4. Route navigation (require a navigation verb or a short direct route utterance)
    is_question = "?" in message or bool(
        re.match(r"^(?:cuant[oa]s?|que|cual|como|donde|por\s+que|how\s+many|what|which|why|status|estado)\b", norm)
    )
    if not opened_engine and (has_nav_verb or (word_count <= 3 and not is_question)):
        for route, keywords in _ROUTE_PATTERNS:
            if _contains_phrase(norm, keywords) >= 0:
                actions.append(ChatAction(type="navigate", value=route))
                break

    for act in actions:
        act.label = _action_label(act.type, act.value, target_lang)

    return actions


def _validate_actions(raw_actions: Any, target_lang: str) -> list[ChatAction]:
    """Whitelist and normalize actions proposed by an LLM."""
    if not isinstance(raw_actions, list):
        return []
    valid: list[ChatAction] = []
    seen_types: set[str] = set()
    for item in raw_actions:
        if not isinstance(item, dict):
            continue
        act_type = str(item.get("type", "")).strip()
        val = str(item.get("value", "")).strip()
        if act_type == "set_theme":
            val = val.lower()
            if val not in ("dark", "light"):
                continue
        elif act_type == "set_language":
            val = val.lower()
            if val not in ("es", "en"):
                continue
        elif act_type == "navigate":
            if val == "/":
                val = "/dashboard"
            if val not in ALLOWED_ROUTES:
                continue
        elif act_type == "open_ai_engine":
            val = "streamlit"
        else:
            continue

        if act_type in seen_types:
            continue
        seen_types.add(act_type)
        valid.append(
            ChatAction(
                type=act_type,  # type: ignore[arg-type]
                value=val,
                label=_action_label(act_type, val, target_lang),
            )
        )
    return valid


def _merge_actions(
    llm_actions: list[ChatAction],
    det_actions: list[ChatAction],
    target_lang: str,
) -> list[ChatAction]:
    """Guarantee explicit deterministic UI commands while keeping valid LLM actions."""
    by_type: dict[str, ChatAction] = {}
    for act in llm_actions:
        by_type[act.type] = act
    for act in det_actions:
        # Deterministic explicit commands take precedence for reliability
        by_type[act.type] = act

    ordered_types = ("set_theme", "set_language", "navigate", "open_ai_engine")
    merged: list[ChatAction] = []
    for act_type in ordered_types:
        if act_type in by_type:
            act = by_type[act_type]
            merged.append(
                ChatAction(
                    type=act.type,
                    value=act.value,
                    label=_action_label(act.type, act.value, target_lang),
                )
            )
    return merged


def _build_soc_snapshot(db: Session) -> dict[str, int]:
    """Run a single lightweight count block for live SOC context (fails safely)."""
    try:
        total_events = int(
            db.execute(
                select(func.count(SecurityEvent.id)).where(SecurityEvent.is_duplicate.is_(False))
            ).scalar_one()
        )
        open_alerts = int(
            db.execute(
                select(func.count(Alert.id)).where(Alert.status.in_(["new", "investigating"]))
            ).scalar_one()
        )
        open_incidents = int(
            db.execute(
                select(func.count(Incident.id)).where(Incident.status.in_(["new", "investigating", "contained"]))
            ).scalar_one()
        )
        correlations = int(db.execute(select(func.count(EventCorrelation.id))).scalar_one())
        return {
            "total_events": total_events,
            "open_alerts": open_alerts,
            "open_incidents": open_incidents,
            "correlations": correlations,
        }
    except Exception as exc:  # pragma: no cover - defensive fallback
        logger.warning("chatbot_soc_snapshot_failed", extra={"error": str(exc)})
        return {"total_events": 0, "open_alerts": 0, "open_incidents": 0, "correlations": 0}


def _resolve_provider(settings: Settings) -> tuple[str, str]:
    """Select active provider & primary model based on configuration."""
    pref = (settings.chatbot_provider or "auto").strip().lower()
    if pref == "openai" and settings.openai_configured:
        return "openai", settings.openai_models_list[0]
    if pref == "gemini" and settings.gemini_configured:
        return "gemini", settings.gemini_model.strip() or "gemini-2.5-flash"
    if pref == "deterministic":
        return "deterministic", DETERMINISTIC_MODEL_NAME

    if settings.openai_configured:
        return "openai", settings.openai_models_list[0]
    if settings.gemini_configured:
        return "gemini", settings.gemini_model.strip() or "gemini-2.5-flash"
    return "deterministic", DETERMINISTIC_MODEL_NAME


def get_chatbot_status(settings: Settings | None = None) -> ChatbotStatusResponse:
    """Return active provider status without leaking credentials."""
    cfg = settings or get_settings()
    active_provider, active_model = _resolve_provider(cfg)
    fallbacks = [m for m in cfg.openai_models_list[1:]] if cfg.openai_configured else []
    return ChatbotStatusResponse(
        active_provider=active_provider,
        active_model=active_model,
        openai_configured=cfg.openai_configured,
        gemini_configured=cfg.gemini_configured,
        fallback_models=fallbacks,
        max_tokens=cfg.chatbot_max_tokens,
    )


def _build_system_prompt(ui_state: ChatUiState, target_lang: str, snapshot: dict[str, int]) -> str:
    routes_str = ",".join(sorted(ALLOWED_ROUTES.keys()))
    lang_name = "English" if target_lang == "en" else "Spanish"
    return (
        "You are SentinelX SOC Assistant. Reply concisely (1-3 sentences) in "
        f"{lang_name} as strict JSON: "
        '{"reply":"...","actions":[{"type":"set_theme|set_language|navigate|open_ai_engine","value":"..."}]}.\n'
        f"UI state: theme={ui_state.theme}, language={ui_state.language}, route={ui_state.route}.\n"
        f"Live SOC counts: events={snapshot['total_events']}, open_alerts={snapshot['open_alerts']}, "
        f"open_incidents={snapshot['open_incidents']}, correlations={snapshot['correlations']}.\n"
        f"Allowed values: set_theme(dark|light), set_language(es|en), open_ai_engine(streamlit), "
        f"navigate({routes_str}). Only emit actions explicitly requested by the user."
    )


def _parse_json_response(raw_text: str) -> tuple[str, list[Any]]:
    text = (raw_text or "").strip()
    if not text:
        return "", []
    # Strip optional markdown code fences if a model wraps JSON
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            reply = str(parsed.get("reply") or "").strip()
            raw_actions = parsed.get("actions") if isinstance(parsed.get("actions"), list) else []
            return reply, raw_actions
    except json.JSONDecodeError:
        pass
    return text[:600], []


def _call_openai(
    settings: Settings,
    req: ChatRequest,
    target_lang: str,
    snapshot: dict[str, int],
) -> tuple[str, list[ChatAction], str, int | None] | None:
    """Call OpenAI Chat Completions with cost cap and automatic fallback models."""
    system_prompt = _build_system_prompt(req.ui_state, target_lang, snapshot)
    max_hist = max(0, settings.chatbot_max_history)
    trimmed_history = req.history[-max_hist:] if max_hist else []

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for item in trimmed_history:
        messages.append({"role": item.role, "content": item.content[:300]})
    messages.append({"role": "user", "content": req.message[:1000]})

    url = f"{settings.openai_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.openai_api_key.strip()}",
        "Content-Type": "application/json",
    }
    max_tokens = max(32, min(int(settings.chatbot_max_tokens), 1024))

    with httpx.Client(timeout=18.0) as client:
        for model_name in settings.openai_models_list:
            payload = {
                "model": model_name,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
            }
            try:
                resp = client.post(url, headers=headers, json=payload)
            except httpx.HTTPError as exc:
                logger.warning("openai_http_error", extra={"model": model_name, "error": str(exc)})
                continue

            if resp.status_code == 200:
                data = resp.json()
                choices = data.get("choices") or []
                raw_content = ""
                if choices and isinstance(choices[0], dict):
                    raw_content = str((choices[0].get("message") or {}).get("content") or "")
                reply_text, raw_actions = _parse_json_response(raw_content)
                usage = data.get("usage") or {}
                total_tokens = usage.get("total_tokens")
                usage_tokens = int(total_tokens) if isinstance(total_tokens, (int, float)) else None
                validated = _validate_actions(raw_actions, target_lang)
                return reply_text, validated, model_name, usage_tokens

            if resp.status_code in (401, 403):
                logger.warning("openai_auth_error", extra={"status_code": resp.status_code})
                return None

            if resp.status_code in (404, 408, 409, 429) or resp.status_code >= 500:
                logger.warning(
                    "openai_fallback_triggered",
                    extra={"model": model_name, "status_code": resp.status_code},
                )
                continue

            logger.warning("openai_unexpected_status", extra={"model": model_name, "status_code": resp.status_code})
            return None

    return None


def _call_gemini(
    settings: Settings,
    req: ChatRequest,
    target_lang: str,
    snapshot: dict[str, int],
) -> tuple[str, list[ChatAction], str, int | None] | None:
    """Call Gemini REST API with strict token cap and JSON response mode."""
    model_name = settings.gemini_model.strip() or "gemini-2.5-flash"
    system_prompt = _build_system_prompt(req.ui_state, target_lang, snapshot)
    max_hist = max(0, settings.chatbot_max_history)
    trimmed_history = req.history[-max_hist:] if max_hist else []

    contents: list[dict[str, Any]] = []
    for item in trimmed_history:
        role = "model" if item.role == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": item.content[:300]}]})
    contents.append({"role": "user", "parts": [{"text": req.message[:1000]}]})

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": settings.gemini_api_key.strip(),
    }
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {
            "maxOutputTokens": max(32, min(int(settings.chatbot_max_tokens), 1024)),
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    try:
        with httpx.Client(timeout=18.0) as client:
            resp = client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        logger.warning("gemini_http_error", extra={"model": model_name, "error": str(exc)})
        return None

    if resp.status_code != 200:
        logger.warning("gemini_error_status", extra={"model": model_name, "status_code": resp.status_code})
        return None

    data = resp.json()
    candidates = data.get("candidates") or []
    raw_content = ""
    if candidates and isinstance(candidates[0], dict):
        parts = (candidates[0].get("content") or {}).get("parts") or []
        if parts and isinstance(parts[0], dict):
            raw_content = str(parts[0].get("text") or "")

    reply_text, raw_actions = _parse_json_response(raw_content)
    usage = data.get("usageMetadata") or {}
    total_tokens = usage.get("totalTokenCount")
    usage_tokens = int(total_tokens) if isinstance(total_tokens, (int, float)) else None
    validated = _validate_actions(raw_actions, target_lang)
    return reply_text, validated, model_name, usage_tokens


def _build_deterministic_reply(
    message: str,
    actions: list[ChatAction],
    target_lang: str,
    snapshot: dict[str, int],
) -> str:
    """Build a crisp, accurate bilingual reply without external LLM calls."""
    is_en = target_lang == "en"
    if actions:
        confirmations: list[str] = []
        for act in actions:
            if act.type == "set_theme":
                if act.value == "dark":
                    confirmations.append("Switched to dark mode" if is_en else "Modo oscuro activado")
                else:
                    confirmations.append("Switched to light mode" if is_en else "Modo claro activado")
            elif act.type == "set_language":
                if act.value == "en":
                    confirmations.append("Language switched to English")
                else:
                    confirmations.append("Idioma cambiado a español")
            elif act.type == "navigate":
                es_lbl, en_lbl = ALLOWED_ROUTES.get(act.value, (act.value, act.value))
                confirmations.append(f"Navigating to {en_lbl}" if is_en else f"Abriendo {es_lbl}")
            elif act.type == "open_ai_engine":
                confirmations.append(
                    "Opening the SentinelX Scientific AI Engine"
                    if is_en
                    else "Abriendo el Motor Científico de IA de SentinelX"
                )
        return ". ".join(confirmations) + "."

    norm = _normalize_text(message)
    status_keywords = (
        "estado",
        "resumen",
        "cuant",
        "alerta",
        "incidente",
        "evento",
        "correlacion",
        "status",
        "summary",
        "how many",
        "alert",
        "incident",
        "event",
        "correlation",
        "soc",
    )
    if any(kw in norm for kw in status_keywords):
        if is_en:
            return (
                f"Live SOC status: {snapshot['total_events']} unique events, "
                f"{snapshot['correlations']} correlations, {snapshot['open_alerts']} open alerts, "
                f"and {snapshot['open_incidents']} active incidents."
            )
        return (
            f"Estado actual del SOC: {snapshot['total_events']} eventos únicos, "
            f"{snapshot['correlations']} correlaciones, {snapshot['open_alerts']} alertas abiertas "
            f"y {snapshot['open_incidents']} incidentes activos."
        )

    if is_en:
        return (
            "I am the SentinelX SOC Assistant. You can ask for live SOC status or give commands such as "
            '"Dark mode", "Switch to Spanish", "Go to audit logs", or "Open AI Engine".'
        )
    return (
        "Soy el Asistente SOC de SentinelX. Puedes consultar el estado del SOC o usar comandos como "
        '"Modo oscuro", "Cambia a inglés", "Ir a auditoría" o "Abrir motor IA".'
    )


def handle_chat(
    db: Session,
    req: ChatRequest,
    actor: Actor,
    settings: Settings | None = None,
) -> ChatResponse:
    """Process a text or voice message, execute provider routing, and record an audit log."""
    cfg = settings or get_settings()
    det_actions = extract_deterministic_actions(req.message, req.ui_state)

    # Determine target reply language (honor an explicit language switch in the same turn)
    target_lang = req.ui_state.language
    for act in det_actions:
        if act.type == "set_language" and act.value in ("es", "en"):
            target_lang = act.value  # type: ignore[assignment]

    snapshot = _build_soc_snapshot(db)
    resolved_provider, _ = _resolve_provider(cfg)

    provider = "deterministic"
    model_used = DETERMINISTIC_MODEL_NAME
    usage_tokens: int | None = None
    degraded = False
    llm_reply = ""
    llm_actions: list[ChatAction] = []

    if resolved_provider == "openai":
        result = _call_openai(cfg, req, target_lang, snapshot)
        if result is not None:
            llm_reply, llm_actions, model_used, usage_tokens = result
            provider = "openai"
        else:
            degraded = True
    elif resolved_provider == "gemini":
        result = _call_gemini(cfg, req, target_lang, snapshot)
        if result is not None:
            llm_reply, llm_actions, model_used, usage_tokens = result
            provider = "gemini"
        else:
            degraded = True

    # Re-evaluate target language if LLM detected a language switch
    for act in llm_actions:
        if act.type == "set_language" and act.value in ("es", "en"):
            target_lang = act.value  # type: ignore[assignment]

    final_actions = _merge_actions(llm_actions, det_actions, target_lang)
    reply = llm_reply.strip() if llm_reply.strip() else _build_deterministic_reply(
        req.message, final_actions, target_lang, snapshot
    )

    audit_action = (
        "voice_command"
        if req.input_mode == "voice" and final_actions
        else ("chat_command" if final_actions else "chat_query")
    )
    audit.record(
        db,
        module="chatbot",
        action=audit_action,
        actor=actor,
        entity_type="chatbot",
        details={
            "input_mode": req.input_mode,
            "message_preview": req.message[:160],
            "actions": [a.model_dump() for a in final_actions],
            "provider": provider,
            "model": model_used,
            "usage_tokens": usage_tokens,
            "degraded": degraded,
        },
    )

    return ChatResponse(
        reply=reply,
        actions=final_actions,
        provider=provider,
        model=model_used,
        input_mode=req.input_mode,
        usage_tokens=usage_tokens,
        degraded=degraded,
    )
