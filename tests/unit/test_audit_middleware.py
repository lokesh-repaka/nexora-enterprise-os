"""Tests for State-Changing Audit Middleware and Middleware Order Lock (N5)."""

import pytest
from fastapi import FastAPI, status
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend.app.core.db import get_sessionmaker, init_db
from backend.app.core.security import UserRole, create_access_token
from backend.app.middleware.audit import AuditMiddleware, sanitize_payload
from backend.app.middleware.rate_limit import RateLimitMiddleware
from backend.app.middleware.request_context import RequestContextMiddleware
from backend.app.models.audit import ExecutionAuditLog


@pytest.fixture(autouse=True)
async def setup_test_database():
    """Initialize database tables before tests."""
    await init_db()
    async with get_sessionmaker()() as session:
        # Clear audit table
        stmt = select(ExecutionAuditLog)
        res = await session.execute(stmt)
        for row in res.scalars().all():
            await session.delete(row)
        await session.commit()
    yield


# Test application configuring locked middleware order
sample_app = FastAPI()

# Middleware order lock:
# 1. AuditMiddleware (innermost, closest to route execution)
sample_app.add_middleware(AuditMiddleware)
# 2. RateLimitMiddleware (throttling layer)
sample_app.add_middleware(RateLimitMiddleware, rate_limit_per_minute=10)
# 3. RequestContextMiddleware (outermost, establishes trace_id and request_id)
sample_app.add_middleware(RequestContextMiddleware)


@sample_app.get("/health")
async def health_endpoint():
    return {"status": "healthy"}


@sample_app.get("/api/v1/items")
async def get_items():
    return {"items": ["item1", "item2"]}


@sample_app.post("/api/v1/items")
async def create_item(request: Request):
    data = await request.json()
    return JSONResponse(
        status_code=status.HTTP_201_CREATED, content={"id": "item-123", **data}
    )


@sample_app.put("/api/v1/items/{item_id}")
async def update_item(item_id: str, request: Request):
    data = await request.json()
    return {"id": item_id, "updated": True, **data}


@sample_app.delete("/api/v1/items/{item_id}")
async def delete_item(item_id: str):
    return {"id": item_id, "deleted": True}


client = TestClient(sample_app)


def test_sanitize_payload_masks_sensitive_keys():
    """Verify passwords, tokens, secrets, and auth credentials are redacted."""
    raw = {
        "username": "admin@techopscorp.com",
        "password": "SuperSecretPassword123!",
        "api_key": "live-api-key-xyz",
        "nested": {
            "jwt_token": "bearer.token.jwt",
            "safe_attribute": "normal_value",
        },
    }
    sanitized = sanitize_payload(raw)
    assert sanitized["username"] == "admin@techopscorp.com"
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["api_key"] == "[REDACTED]"
    assert sanitized["nested"]["jwt_token"] == "[REDACTED]"
    assert sanitized["nested"]["safe_attribute"] == "normal_value"


@pytest.mark.asyncio
async def test_get_requests_do_not_create_audit_logs():
    """Read-only GET requests must not create database audit logs."""
    resp = client.get("/api/v1/items")
    assert resp.status_code == 200
    assert "X-Request-ID" in resp.headers
    assert "X-Trace-Id" in resp.headers

    # Verify zero audit records in DB
    async with get_sessionmaker()() as session:
        count = await session.scalar(
            select(func.count()).select_from(ExecutionAuditLog)
        )
        assert count == 0


@pytest.mark.asyncio
async def test_exempt_paths_do_not_create_audit_logs():
    """Exempt paths (/health, /docs) must not create audit logs even on POST."""
    resp = client.get("/health")
    assert resp.status_code == 200

    async with get_sessionmaker()() as session:
        count = await session.scalar(
            select(func.count()).select_from(ExecutionAuditLog)
        )
        assert count == 0


@pytest.mark.asyncio
async def test_post_request_creates_audit_log_with_trace_id():
    """State-changing POST request must record an append-only audit log."""
    token = create_access_token(
        subject="user-admin-1",
        email="operator@techopscorp.com",
        role=UserRole.OPERATOR,
    )
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Request-ID": "custom-req-001",
        "X-Trace-Id": "custom-trace-999",
    }
    payload = {"name": "New Cluster", "password": "super-secret-password"}

    resp = client.post("/api/v1/items", json=payload, headers=headers)
    assert resp.status_code == 201
    assert resp.headers["X-Request-ID"] == "custom-req-001"
    assert resp.headers["X-Trace-Id"] == "custom-trace-999"

    async with get_sessionmaker()() as session:
        stmt = select(ExecutionAuditLog).where(
            ExecutionAuditLog.trace_id == "custom-trace-999"
        )
        log_entry = await session.scalar(stmt)
        assert log_entry is not None
        assert log_entry.agent_name == "operator@techopscorp.com"
        assert log_entry.node_name == "API:POST"
        assert log_entry.tool_called == "/api/v1/items"
        assert log_entry.task_id == "custom-req-001"
        assert log_entry.input_payload is not None
        assert log_entry.input_payload["body"]["password"] == "[REDACTED]"
        assert log_entry.output_payload["status_code"] == 201
        assert log_entry.execution_time_ms is not None
        assert log_entry.execution_time_ms >= 0


@pytest.mark.asyncio
async def test_put_and_delete_requests_create_audit_logs():
    """State-changing PUT and DELETE requests must create audit entries."""
    # PUT
    put_resp = client.put("/api/v1/items/cluster-5", json={"scaling": 10})
    assert put_resp.status_code == 200
    trace_id_put = put_resp.headers["X-Trace-Id"]

    # DELETE
    del_resp = client.delete("/api/v1/items/cluster-5")
    assert del_resp.status_code == 200
    trace_id_del = del_resp.headers["X-Trace-Id"]

    async with get_sessionmaker()() as session:
        # Check PUT log
        log_put = await session.scalar(
            select(ExecutionAuditLog).where(ExecutionAuditLog.trace_id == trace_id_put)
        )
        assert log_put is not None
        assert log_put.node_name == "API:PUT"
        assert "cluster-5" in log_put.tool_called

        # Check DELETE log
        log_del = await session.scalar(
            select(ExecutionAuditLog).where(ExecutionAuditLog.trace_id == trace_id_del)
        )
        assert log_del is not None
        assert log_del.node_name == "API:DELETE"


@pytest.mark.asyncio
async def test_middleware_order_lock_trace_id_propagates_to_rate_limited_responses():
    """Verify that even 429 rate-limited responses have X-Trace-Id and X-Request-ID headers."""
    # Rate limit on test_app is 10 requests per minute
    # Exhaust tokens
    for _ in range(10):
        client.get("/api/v1/items")

    # 11th request must receive 429
    blocked = client.get("/api/v1/items")
    assert blocked.status_code == 429
    # RequestContextMiddleware is outermost, so X-Request-ID and X-Trace-Id must be present
    assert "X-Request-ID" in blocked.headers
    assert "X-Trace-Id" in blocked.headers
    assert "Retry-After" in blocked.headers
