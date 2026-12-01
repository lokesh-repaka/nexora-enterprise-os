"""Unit tests verifying multi-service Docker Compose stack (P14-4).

Validates docker-compose.yml offline with yaml.safe_load:
- Services: postgres (pgvector/pgvector:pg16), redis (redis:7-alpine),
  backend (FastAPI on :8000), frontend (Next.js OCC on :3001).
- Healthchecks & service_healthy dependency ordering.
- Named persistent volumes & isolated bridge network.
- Zero hardcoded live cloud credentials.
"""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
COMPOSE_PATH = REPO_ROOT / "docker-compose.yml"


def test_docker_compose_file_exists_and_parses():
    """TC-CMP-001: Verify docker-compose.yml exists and is valid YAML."""
    assert COMPOSE_PATH.exists(), f"Missing {COMPOSE_PATH}"
    data = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert "services" in data
    assert {"postgres", "redis", "backend", "frontend"}.issubset(
        set(data["services"].keys())
    )


def test_docker_compose_wires_pgvector_redis_fastapi_and_nextjs():
    """TC-CMP-002: Verify pgvector image, Redis, healthchecks, depends_on, ports, and volumes."""
    data = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
    services = data["services"]

    # PostgreSQL + pgvector
    pg = services["postgres"]
    assert "pgvector/pgvector:pg16" in pg["image"]
    assert "healthcheck" in pg
    assert any("schema.sql" in str(v) for v in pg.get("volumes", []))

    # Redis
    redis_svc = services["redis"]
    assert "redis:7" in redis_svc["image"]
    assert "healthcheck" in redis_svc

    # FastAPI backend
    backend = services["backend"]
    assert backend["build"]["dockerfile"] == "backend/Dockerfile"
    assert any(":8000" in str(p) for p in backend.get("ports", []))
    assert backend["depends_on"]["postgres"]["condition"] == "service_healthy"
    assert backend["depends_on"]["redis"]["condition"] == "service_healthy"
    assert "healthcheck" in backend

    # Next.js OCC frontend
    frontend = services["frontend"]
    assert frontend["build"]["context"] == "./frontend"
    assert frontend["build"]["dockerfile"] == "Dockerfile"
    assert any(":3001" in str(p) for p in frontend.get("ports", []))
    assert frontend["depends_on"]["backend"]["condition"] == "service_healthy"

    # Persistent volumes and dedicated network
    assert {"postgres_data", "redis_data"}.issubset(set(data.get("volumes", {}).keys()))
    assert "nexora_net" in data.get("networks", {})


def test_docker_compose_contains_no_hardcoded_live_secrets():
    """TC-CMP-003: Verify docker-compose.yml embeds zero live API keys or service-role secrets."""
    raw = COMPOSE_PATH.read_text(encoding="utf-8")
    for forbidden in ("sk-proj-", "sk-ant-", "SUPABASE_SERVICE_ROLE_KEY=eyJ"):
        assert forbidden not in raw
