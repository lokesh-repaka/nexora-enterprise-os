"""API integration tests for /health and /health/ready endpoints (N1, N5)."""

import pytest
from starlette.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client():
    """Create test client for FastAPI application."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def test_health_liveness(client):
    """Verify /health returns 200 OK and valid service metadata."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "timestamp" in data
    assert "version" in data
    assert data["service"] == "techops-core-api"

    # Verify X-Request-ID and X-Trace-Id response headers (N5)
    assert "x-request-id" in response.headers
    assert "x-trace-id" in response.headers
    assert len(response.headers["x-request-id"]) > 0
    assert len(response.headers["x-trace-id"]) > 0


def test_health_readiness_healthy(client):
    """Verify /health/ready reports per-service status (db, vector, redis, llm)."""
    response = client.get("/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert "services" in data

    services = data["services"]
    assert "database" in services
    assert "vector_store" in services
    assert "redis" in services
    assert "llm_provider" in services

    assert services["vector_store"]["status"] in {"ready", "healthy"}
    assert services["redis"]["status"] in {"ready", "healthy"}
    assert services["llm_provider"]["status"] in {"ready", "healthy"}


def test_health_readiness_degraded_status(monkeypatch, client):
    """Verify failing integration marks readiness as 'degraded' rather than 500 error."""
    from backend.app.api import health

    # Simulate database degradation
    monkeypatch.setattr(
        health,
        "check_database_health",
        lambda: {"status": "degraded", "error": "simulated connection timeout"},
    )

    response = client.get("/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "degraded"
    assert data["services"]["database"]["status"] == "degraded"
