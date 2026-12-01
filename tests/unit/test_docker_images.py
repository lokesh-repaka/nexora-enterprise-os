"""Unit tests verifying multi-stage, non-root Dockerfiles and .dockerignore (P14-3).

Validates container build hygiene and security invariants offline:
- backend/Dockerfile: multi-stage (builder -> runtime), non-root USER, HEALTHCHECK, port 8000, zero secrets.
- frontend/Dockerfile: multi-stage (deps -> builder -> runner), non-root USER, standalone Next.js output, HEALTHCHECK, port 3001.
- .dockerignore and frontend/.dockerignore: exclude .git, .env, caches, node_modules, .venv, and Terraform state.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_docker_files_exist():
    """TC-DOC-001: Verify backend/Dockerfile, frontend/Dockerfile, and .dockerignore files exist."""
    required = [
        REPO_ROOT / "backend" / "Dockerfile",
        REPO_ROOT / "frontend" / "Dockerfile",
        REPO_ROOT / ".dockerignore",
        REPO_ROOT / "frontend" / ".dockerignore",
    ]
    missing = [str(p) for p in required if not p.exists()]
    assert not missing, f"Missing container build files: {missing}"


def test_backend_dockerfile_is_multistage_nonroot_with_healthcheck():
    """TC-DOC-002: Verify backend/Dockerfile uses multi-stage build, non-root USER, and /health check."""
    src = (REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")

    from_stages = re.findall(r"^FROM\s+.+$", src, flags=re.MULTILINE)
    assert len(from_stages) >= 2, (
        "backend/Dockerfile must be multi-stage (>= 2 FROM statements)"
    )
    assert "AS builder" in src
    assert "AS runtime" in src
    assert re.search(r"^USER\s+(?!root\b)\S+", src, flags=re.MULTILINE), (
        "backend/Dockerfile must switch to a non-root USER"
    )
    assert "HEALTHCHECK" in src
    assert "/health" in src
    assert "EXPOSE 8000" in src
    assert "backend.app.main:app" in src
    # Security: never embed live secrets in Dockerfile
    for forbidden in (
        "OPENAI_API_KEY=",
        "ANTHROPIC_API_KEY=",
        "SUPABASE_SERVICE_ROLE_KEY=",
    ):
        assert forbidden not in src


def test_frontend_dockerfile_is_multistage_nonroot_standalone():
    """TC-DOC-003: Verify frontend/Dockerfile uses 3-stage standalone build, non-root USER, and port 3001."""
    src = (REPO_ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    next_cfg = (REPO_ROOT / "frontend" / "next.config.ts").read_text(encoding="utf-8")

    from_stages = re.findall(r"^FROM\s+.+$", src, flags=re.MULTILINE)
    assert len(from_stages) >= 3, (
        "frontend/Dockerfile must have deps, builder, and runner stages"
    )
    assert "AS deps" in src
    assert "AS builder" in src
    assert "AS runner" in src
    assert re.search(r"^USER\s+(?!root\b)\S+", src, flags=re.MULTILINE), (
        "frontend/Dockerfile must switch to a non-root USER"
    )
    assert "HEALTHCHECK" in src
    assert "EXPOSE 3001" in src
    assert 'output: "standalone"' in next_cfg
    assert "server.js" in src


def test_dockerignore_excludes_secrets_and_dev_caches():
    """TC-DOC-004: Verify root and frontend .dockerignore exclude secrets, .git, caches, and state files."""
    root_ignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
    fe_ignore = (REPO_ROOT / "frontend" / ".dockerignore").read_text(encoding="utf-8")

    for pattern in (
        ".git",
        ".env",
        ".venv",
        "__pycache__",
        ".pytest_cache",
        "node_modules",
        ".terraform",
    ):
        assert pattern in root_ignore, f"Root .dockerignore missing '{pattern}'"

    for pattern in ("node_modules", ".next", ".env"):
        assert pattern in fe_ignore, f"frontend/.dockerignore missing '{pattern}'"
