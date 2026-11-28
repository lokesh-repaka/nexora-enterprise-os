"""Unit tests for centralized configuration (Settings)."""

from decimal import Decimal

from backend.app.core.config import Settings, get_settings


def test_settings_defaults():
    """Verify default configurations align with TechOps Corp platform specifications."""
    settings = Settings()

    assert (
        settings.PROJECT_NAME
        == "TechOps Corp Autonomous Business Operations & Agentic DevOps Platform"
    )
    assert settings.API_V1_STR == "/api/v1"
    assert settings.ENV in {"development", "test", "staging", "production"}
    assert settings.LLM_PROVIDER == "fake"
    assert settings.VECTOR_STORE == "memory"
    assert settings.RATE_LIMIT_PER_MINUTE == 60
    assert settings.MAX_UPLOAD_MB == 10
    assert settings.FOLLOWUP_SILENCE_DAYS == 3
    assert settings.TOOL_TIMEOUT_SECONDS == 10
    assert settings.MAX_TOOL_RETRIES == 3
    assert settings.MIN_CONFIDENCE_THRESHOLD == 0.90
    assert settings.HITL_EXPIRY_HOURS == 48

    # Monetary precision invariant: Decimal, never float
    assert isinstance(settings.HITL_DEAL_VALUE_THRESHOLD, Decimal)
    assert settings.HITL_DEAL_VALUE_THRESHOLD == Decimal("25000.00")


def test_settings_caching():
    """Verify get_settings returns the singleton cached instance."""
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2


def test_settings_env_override(monkeypatch):
    """Verify environment variables take precedence over defaults."""
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "120")
    monkeypatch.setenv("HITL_DEAL_VALUE_THRESHOLD", "50000.50")

    custom_settings = Settings()
    assert custom_settings.LLM_PROVIDER == "openai"
    assert custom_settings.RATE_LIMIT_PER_MINUTE == 120
    assert custom_settings.HITL_DEAL_VALUE_THRESHOLD == Decimal("50000.50")
