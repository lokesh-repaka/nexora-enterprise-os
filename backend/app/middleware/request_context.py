"""Request context middleware managing X-Request-ID and X-Trace-Id propagation (N5)."""

import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from backend.app.core.logging import (
    get_logger,
    set_request_id,
    set_trace_id,
)

logger = get_logger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Middleware extracting or generating X-Request-ID and X-Trace-Id headers."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Extract or generate X-Request-ID
        req_id = request.headers.get("x-request-id") or str(uuid.uuid4())

        # Extract or generate X-Trace-Id
        trace_id = request.headers.get("x-trace-id") or str(uuid.uuid4())

        # Bind to contextual storage for structured logging
        set_request_id(req_id)
        set_trace_id(trace_id)

        try:
            response: Response = await call_next(request)
        finally:
            # Clean up context to avoid leakage across async tasks
            set_request_id(None)
            set_trace_id(None)

        # Attach headers to response (N5)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Trace-Id"] = trace_id

        return response
