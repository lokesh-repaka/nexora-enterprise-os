"""Unit tests for Request Context Middleware and App Factory."""

import uuid

import pytest
from starlette.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client():
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


def test_middleware_generates_fresh_ids_when_missing(client):
    """Verify middleware assigns new UUIDs for X-Request-ID and X-Trace-Id when omitted."""
    response = client.get("/health")
    assert response.status_code == 200

    req_id = response.headers.get("x-request-id")
    trace_id = response.headers.get("x-trace-id")

    assert req_id is not None
    assert trace_id is not None

    # Verify UUID format validity
    uuid.UUID(req_id)
    uuid.UUID(trace_id)


def test_middleware_preserves_incoming_ids(client):
    """Verify middleware respects client-provided request and trace IDs."""
    custom_req_id = "req-custom-client-12345"
    custom_trace_id = "trace-custom-distributed-67890"

    headers = {
        "X-Request-ID": custom_req_id,
        "X-Trace-Id": custom_trace_id,
    }
    response = client.get("/health", headers=headers)
    assert response.status_code == 200

    assert response.headers.get("x-request-id") == custom_req_id
    assert response.headers.get("x-trace-id") == custom_trace_id


def test_app_factory_configuration():
    """Verify create_app produces a valid FastAPI instance with configured settings."""
    app = create_app()
    assert (
        app.title
        == "TechOps Corp Autonomous Business Operations & Agentic DevOps Platform"
    )

    # Route verification
    openapi_paths = list(app.openapi()["paths"].keys())
    assert "/health" in openapi_paths
    assert "/health/ready" in openapi_paths
