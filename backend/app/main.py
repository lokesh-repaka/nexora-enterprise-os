"""Main application entrypoint and FastAPI application factory."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from backend.app.api.accounts import router as accounts_router
from backend.app.api.approvals import router as approvals_router
from backend.app.api.auth import router as auth_router
from backend.app.api.devops import router as devops_router
from backend.app.api.health import router as health_router
from backend.app.api.inbound import router as inbound_router
from backend.app.api.knowledge import router as knowledge_router
from backend.app.api.workflows import router as workflows_router
from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger, setup_logging
from backend.app.middleware.audit import AuditMiddleware
from backend.app.middleware.rate_limit import RateLimitMiddleware
from backend.app.middleware.request_context import RequestContextMiddleware

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context manager managing startup and shutdown tasks."""
    settings = get_settings()
    setup_logging(level="DEBUG" if settings.DEBUG else "INFO")
    logger.info(
        "Starting TechOps Corp Platform API",
        extra={"env": settings.ENV, "version": "1.0.0"},
    )

    try:
        yield
    finally:
        logger.info("Shutting down TechOps Corp Platform API cleanly")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title=settings.PROJECT_NAME,
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Canonical locked middleware stack (executed in reverse of addition):
    # 1. Audit middleware (innermost, intercepts state-changing requests and records execution)
    app.add_middleware(AuditMiddleware)

    # 2. Rate limit middleware for Redis token-bucket throttling (N6)
    app.add_middleware(RateLimitMiddleware)

    # 3. Request context middleware for X-Request-ID and X-Trace-Id propagation (N5)
    app.add_middleware(RequestContextMiddleware)

    # 4. CORS configuration (outermost, handles cross-origin preflight)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount unprefixed health routes (/health, /health/ready)
    app.include_router(health_router)

    # Mount authentication routes under /auth and /api/v1/auth
    app.include_router(auth_router, prefix="/auth")
    app.include_router(auth_router, prefix="/api/v1/auth")

    # Mount browse and ingest endpoints under /api/v1
    app.include_router(accounts_router, prefix="/api/v1")
    app.include_router(approvals_router, prefix="/api/v1")
    app.include_router(workflows_router, prefix="/api/v1")
    app.include_router(inbound_router, prefix="/api/v1")
    app.include_router(knowledge_router, prefix="/api/v1")
    app.include_router(devops_router, prefix="/api/v1")

    return app


# Root FastAPI app instance
app = create_app()
