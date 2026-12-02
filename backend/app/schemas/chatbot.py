"""Schemas for the SentinelX bilingual voice and text command chatbot."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChatHistoryItem(BaseModel):
    """Single historical turn sent by the client (trimmed server-side)."""

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatUiState(BaseModel):
    """Current frontend UI state used to tailor actions and responses."""

    theme: Literal["light", "dark"] = "dark"
    language: Literal["es", "en"] = "es"
    route: str = Field(default="/", max_length=128)


class ChatRequest(BaseModel):
    """Inbound text or voice transcript sent to the SentinelX SOC chatbot."""

    message: str = Field(min_length=1, max_length=1000)
    input_mode: Literal["text", "voice"] = "text"
    ui_state: ChatUiState = Field(default_factory=ChatUiState)
    history: list[ChatHistoryItem] = Field(default_factory=list, max_length=20)


class ChatAction(BaseModel):
    """Executable frontend UI command returned alongside the assistant reply."""

    type: Literal["set_theme", "set_language", "navigate", "open_ai_engine"]
    value: str = Field(min_length=1, max_length=128)
    label: str = ""


class ChatResponse(BaseModel):
    """Assistant response with optional executable UI actions and telemetry metadata."""

    reply: str
    actions: list[ChatAction] = Field(default_factory=list)
    provider: str
    model: str
    input_mode: Literal["text", "voice"]
    usage_tokens: int | None = None
    degraded: bool = False


class ChatbotStatusResponse(BaseModel):
    """Active chatbot provider configuration (never exposes raw API keys)."""

    active_provider: str
    active_model: str
    openai_configured: bool
    gemini_configured: bool
    fallback_models: list[str]
    max_tokens: int
