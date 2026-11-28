"""Audit Middleware logging all state-changing HTTP requests to append-only storage (N5)."""

import json
import time
import uuid
from typing import Any, ClassVar

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from backend.app.core.db import get_sessionmaker
from backend.app.core.logging import get_logger, get_request_id, get_trace_id
from backend.app.core.security import decode_token
from backend.app.repositories.audit import ExecutionAuditLogRepository

logger = get_logger(__name__)

SENSITIVE_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "password",
        "secret",
        "token",
        "api_key",
        "jwt_token",
        "access_token",
        "refresh_token",
        "authorization",
        "credentials",
    }
)


def sanitize_payload(payload: Any) -> Any:
    """Recursively scrub sensitive keys and credentials from audit payloads."""
    if isinstance(payload, dict):
        sanitized: dict[str, Any] = {}
        for key, value in payload.items():
            if any(sensitive in key.lower() for sensitive in SENSITIVE_FIELD_NAMES):
                sanitized[key] = "[REDACTED]"
            else:
                sanitized[key] = sanitize_payload(value)
        return sanitized
    if isinstance(payload, list):
        return [sanitize_payload(item) for item in payload]
    return payload


class AuditMiddleware(BaseHTTPMiddleware):
    """Middleware capturing and persisting every state-changing HTTP request to ExecutionAuditLog."""

    STATE_CHANGING_METHODS: ClassVar[frozenset[str]] = frozenset(
        {"POST", "PUT", "PATCH", "DELETE"}
    )
    EXEMPT_PREFIXES: ClassVar[tuple[str, ...]] = (
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
    )

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    def _extract_actor(self, request: Request) -> str:
        """Extract authenticated actor identity from Authorization header."""
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()
            try:
                payload = decode_token(token, expected_type="access")
                return payload.email or payload.sub
            except HTTPException:
                pass
        return "anonymous"

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        method = request.method.upper()
        path = request.url.path

        # Only audit state-changing methods on non-exempt paths
        is_state_changing = method in self.STATE_CHANGING_METHODS
        is_exempt = any(path.startswith(prefix) for prefix in self.EXEMPT_PREFIXES)

        if not is_state_changing or is_exempt:
            return await call_next(request)

        # Buffer request body to allow re-reading by downstream handlers
        body_bytes = await request.body()

        async def receive() -> dict[str, Any]:
            return {"type": "http.request", "body": body_bytes}

        buffered_request = Request(request.scope, receive=receive)

        # Parse and sanitize body if JSON
        parsed_body: Any = None
        if body_bytes:
            try:
                parsed_body = json.loads(body_bytes.decode("utf-8"))
                parsed_body = sanitize_payload(parsed_body)
            except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
                parsed_body = {"raw_bytes_len": len(body_bytes)}

        actor = self._extract_actor(buffered_request)
        task_id = (
            get_request_id()
            or buffered_request.headers.get("x-request-id")
            or str(uuid.uuid4())
        )
        trace_id = (
            get_trace_id()
            or buffered_request.headers.get("x-trace-id")
            or str(uuid.uuid4())
        )

        start_time = time.perf_counter()
        response = await call_next(buffered_request)
        execution_time_ms = max(0, int((time.perf_counter() - start_time) * 1000))

        # Asynchronously record to immutable audit log table
        input_payload = {
            "method": method,
            "path": path,
            "query_params": dict(buffered_request.query_params),
            "client_ip": buffered_request.client.host
            if buffered_request.client
            else "unknown",
            "body": parsed_body,
        }
        output_payload = {
            "status_code": response.status_code,
        }

        try:
            async with get_sessionmaker()() as session:
                repo = ExecutionAuditLogRepository(session)
                await repo.append(
                    task_id=task_id,
                    node_name=f"API:{method}",
                    agent_name=actor,
                    tool_called=path,
                    input_payload=input_payload,
                    output_payload=output_payload,
                    execution_time_ms=execution_time_ms,
                    trace_id=trace_id,
                )
        except (SQLAlchemyError, OSError) as exc:
            logger.error(
                "Failed to record state-changing audit log to database",
                extra={"error": str(exc), "trace_id": trace_id},
            )

        logger.info(
            "State-changing request audited",
            extra={
                "actor": actor,
                "method": method,
                "path": path,
                "status_code": response.status_code,
                "execution_time_ms": execution_time_ms,
                "trace_id": trace_id,
            },
        )

        return response
