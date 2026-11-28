"""Centralized application configuration using Pydantic Settings.

Single source of truth for runtime environment variables, thresholds, and provider configurations.
"""

from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for TechOps Corp Enterprise Platform."""

    # Project Information
    PROJECT_NAME: str = (
        "TechOps Corp Autonomous Business Operations & Agentic DevOps Platform"
    )
    API_V1_STR: str = "/api/v1"
    ENV: Literal["development", "test", "staging", "production"] = "development"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:3001"]

    # Database & Persistence
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/techops.db"
    DATABASE_ECHO: bool = False

    # Redis & Caching
    REDIS_URL: str = "redis://localhost:6379/0"
    USE_FAKE_REDIS: bool = True

    # Security & Identity (JWT / RBAC)
    JWT_SECRET_KEY: str = "dev-insecure-secret-key-change-in-prod-32bytes-min"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # AI & Model Providers (N1, N2)
    LLM_PROVIDER: str = "fake"
    LLM_MODEL: str = "fake-model"
    LLM_TEMPERATURE: float = 0.0
    EMBEDDING_PROVIDER: str = "fake"
    EMBEDDING_MODEL: str = "text-embedding-3-small"

    # Live Provider Credentials
    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    GOOGLE_API_KEY: str | None = None
    MISTRAL_API_KEY: str | None = None
    GROQ_API_KEY: str | None = None
    COHERE_API_KEY: str | None = None
    AZURE_OPENAI_API_KEY: str | None = None
    AZURE_OPENAI_ENDPOINT: str | None = None
    AZURE_OPENAI_API_VERSION: str = "2024-02-15-preview"
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Vector Store
    VECTOR_STORE: Literal["memory", "qdrant"] = "memory"
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str | None = None
    QDRANT_COLLECTION: str = "techops_knowledge"

    # Deterministic Governance & ICP Thresholds
    # Invariant: Monetary thresholds strictly use Decimal (never float)
    HITL_DEAL_VALUE_THRESHOLD: Decimal = Decimal("25000.00")
    HITL_EXPIRY_HOURS: int = 48
    MIN_CONFIDENCE_THRESHOLD: float = 0.90
    FOLLOWUP_SILENCE_DAYS: int = 3
    RATE_LIMIT_PER_MINUTE: int = 60
    MAX_UPLOAD_MB: int = 10
    TOOL_TIMEOUT_SECONDS: int = 10
    MAX_TOOL_RETRIES: int = 3

    # Infrastructure & DevOps
    TERRAFORM_STATE_BACKEND: Literal["local", "s3", "azurerm", "gcs"] = "local"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return the cached singleton Settings instance."""
    return Settings()
