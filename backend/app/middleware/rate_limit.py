"""Token-Bucket Rate Limiter Middleware (N6).

Enforces per-operator and per-client request limits using Redis token-bucket state.
Adds standard X-RateLimit-* and Retry-After HTTP headers.
"""

import math
from typing import ClassVar

from fastapi import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.core.redis import TokenBucketRateLimiter
from backend.app.core.security import decode_token

logger = get_logger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware enforcing distributed token-bucket rate limits per operator/client (N6)."""

    EXEMPT_PREFIXES: ClassVar[tuple[str, ...]] = (
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
    )

    def __init__(
        self,
        app: ASGIApp,
        rate_limit_per_minute: int | None = None,
    ) -> None:
        super().__init__(app)
        self.rate_limit_per_minute = rate_limit_per_minute
        self.limiter = TokenBucketRateLimiter(
            rate_limit_per_minute=rate_limit_per_minute
        )

    def _extract_identifier(self, request: Request) -> str:
        """Extract operator identity from JWT or fallback to client IP."""
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1].strip()
            try:
                payload = decode_token(token, expected_type="access")
                return f"user:{payload.sub}"
            except HTTPException as exc:
                logger.debug(
                    "Failed to extract user from token for rate limiting",
                    extra={"detail": exc.detail},
                )

        # Check forwarded headers if behind reverse proxy
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()
            return f"ip:{client_ip}"

        client_host = request.client.host if request.client else "unknown"
        return f"ip:{client_host}"

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        # Exempt health and OpenAPI documentation endpoints
        path = request.url.path
        if any(path.startswith(prefix) for prefix in self.EXEMPT_PREFIXES):
            return await call_next(request)

        settings = get_settings()
        capacity = self.rate_limit_per_minute or settings.RATE_LIMIT_PER_MINUTE
        identifier = self._extract_identifier(request)

        allowed, remaining, retry_after = await self.limiter.check_rate_limit(
            identifier
        )

        fill_rate = float(capacity) / 60.0
        reset_seconds = (
            math.ceil((capacity - remaining) / fill_rate) if fill_rate > 0 else 0
        )

        if not allowed:
            logger.warning(
                "Rate limit exceeded",
                extra={
                    "identifier": identifier,
                    "path": path,
                    "retry_after": retry_after,
                },
            )
            return JSONResponse(
                status_code=429,
                content={
                    "detail": f"Rate limit exceeded. Try again in {retry_after} seconds.",
                    "retry_after": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(capacity),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(retry_after),
                },
            )

        response = await call_next(request)

        # Attach rate limit metadata headers
        response.headers["X-RateLimit-Limit"] = str(capacity)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(reset_seconds)

        return response
