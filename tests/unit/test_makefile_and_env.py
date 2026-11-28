"""Tests for Makefile targets and .env.example configuration.

Verifies:
1. Makefile targets exist and have valid syntax.
2. .env.example documents every variable required by Settings.
3. Settings cleanly parses .env.example values with correct types and Decimal precision.
4. No sensitive live credentials are leaked in .env.example.
"""

import subprocess
from decimal import Decimal
from pathlib import Path

import pytest

from backend.app.core.config import Settings

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_makefile_exists():
    """Verify Makefile exists at repository root."""
    makefile = REPO_ROOT / "Makefile"
    assert makefile.exists(), "Makefile does not exist at repository root."


@pytest.mark.parametrize(
    "target",
    [
        "setup",
        "demo",
        "ingest",
        "backend",
        "frontend",
        "test",
        "eval",
        "lint",
        "format",
        "clean",
    ],
)
def test_makefile_target_defined(target: str):
    """Verify required targets are declared in Makefile."""
    makefile = REPO_ROOT / "Makefile"
    content = makefile.read_text(encoding="utf-8")
    assert f"{target}:" in content, f"Target '{target}' not found in Makefile."


@pytest.mark.parametrize(
    "target",
    [
        "help",
        "setup",
        "demo",
        "ingest",
        "backend",
        "frontend",
        "test",
        "eval",
        "lint",
        "format",
        "clean",
    ],
)
def test_makefile_dry_run(target: str):
    """Verify make -n <target> succeeds (valid syntax and recipes)."""
    result = subprocess.run(
        ["make", "-n", target],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, (
        f"make -n {target} failed with code {result.returncode}:\n{result.stderr}"
    )


def test_env_example_exists():
    """Verify .env.example exists at repository root."""
    env_example = REPO_ROOT / ".env.example"
    assert env_example.exists(), ".env.example does not exist at repository root."


def test_env_example_covers_all_settings_fields():
    """Verify every field defined in Settings is represented in .env.example."""
    env_example = REPO_ROOT / ".env.example"
    content = env_example.read_text(encoding="utf-8")

    settings_fields = Settings.model_fields.keys()
    missing_fields = []

    for field in settings_fields:
        if f"{field}=" not in content:
            missing_fields.append(field)

    assert not missing_fields, (
        f".env.example is missing the following Settings fields: {missing_fields}"
    )


def test_settings_instantiation_from_env_example():
    """Verify Settings instantiates without errors from .env.example."""
    env_example_path = REPO_ROOT / ".env.example"
    # Instantiate Settings directly pointing to .env.example
    settings = Settings(_env_file=str(env_example_path))

    # Validate essential defaults and strict types
    assert settings.PROJECT_NAME.startswith("TechOps Corp")
    assert settings.ENV == "development"
    assert settings.LLM_PROVIDER == "fake"
    assert settings.VECTOR_STORE == "memory"
    assert settings.USE_FAKE_REDIS is True
    assert isinstance(settings.HITL_DEAL_VALUE_THRESHOLD, Decimal)
    assert settings.HITL_DEAL_VALUE_THRESHOLD == Decimal("25000.00")
    assert settings.MIN_CONFIDENCE_THRESHOLD == 0.90
    assert settings.RATE_LIMIT_PER_MINUTE == 60


def test_env_example_no_live_secrets():
    """Verify sensitive API keys are empty in .env.example."""
    env_example_path = REPO_ROOT / ".env.example"
    settings = Settings(_env_file=str(env_example_path))

    # All API keys must be empty strings or None for offline safety
    assert not settings.OPENAI_API_KEY
    assert not settings.ANTHROPIC_API_KEY
    assert not settings.GOOGLE_API_KEY
    assert not settings.MISTRAL_API_KEY
    assert not settings.GROQ_API_KEY
    assert not settings.COHERE_API_KEY
    assert not settings.AZURE_OPENAI_API_KEY
    assert not settings.QDRANT_API_KEY
