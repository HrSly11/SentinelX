"""Application settings loaded from environment variables and ``backend/.env``."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed runtime configuration. Secrets never have real defaults."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://sentinelx:change-me@localhost:5432/sentinelx"
    test_database_url: str = ""

    jwt_secret_key: str = Field(default="dev-only-insecure-secret-change-me", min_length=16)
    jwt_algorithm: str = "HS256"
    jwt_access_minutes: int = 30
    jwt_refresh_days: int = 7

    service_api_key: str = "dev-only-service-key-change-me"
    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    chatbot_provider: str = "auto"  # auto | openai | gemini | deterministic
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_fallback_models: str = "gpt-4.1-nano,gpt-4.1-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    chatbot_max_tokens: int = 280
    chatbot_max_history: int = 6
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    slack_webhook_url: str = ""
    n8n_base_url: str = "http://localhost:5678"
    langflow_base_url: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "sentinelx@localhost"

    frontend_url: str = "http://localhost:5173"

    seed_admin_password: str = "Admin#2026!"
    seed_analyst_password: str = "Analista#2026!"
    seed_supervisor_password: str = "Supervisor#2026!"
    seed_auditor_password: str = "Auditor#2026!"
    seed_demo_data: bool = True

    login_rate_limit_per_minute: int = 10
    password_reset_minutes: int = 30

    @field_validator("database_url", "test_database_url")
    @classmethod
    def _normalize_driver(cls, value: str) -> str:
        """Force the psycopg 3 driver when a plain ``postgresql://`` URL is given."""
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://"):]
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://"):]
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS origins as a list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_test(self) -> bool:
        """True when running the automated test suite."""
        return self.environment.lower() == "test"

    @property
    def slack_configured(self) -> bool:
        """True when a Slack incoming webhook is configured."""
        return bool(self.slack_webhook_url.strip())

    @property
    def openai_configured(self) -> bool:
        """True when an OpenAI API key is configured."""
        return bool(self.openai_api_key.strip())

    @property
    def gemini_configured(self) -> bool:
        """True when a Gemini API key is configured."""
        return bool(self.gemini_api_key.strip())

    @property
    def openai_models_list(self) -> list[str]:
        """Ordered primary + fallback OpenAI model list without duplicates."""
        models: list[str] = []
        for candidate in [self.openai_model, *self.openai_fallback_models.split(",")]:
            cleaned = candidate.strip()
            if cleaned and cleaned not in models:
                models.append(cleaned)
        return models or ["gpt-4o-mini"]


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
