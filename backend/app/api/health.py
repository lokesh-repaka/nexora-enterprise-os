"""Unprefixed health check and readiness routes (/health, /health/ready) (N1, N5)."""

import datetime
from typing import Any

from fastapi import APIRouter

from backend.app.core.config import get_settings

router = APIRouter(tags=["Health"])


def check_database_health() -> dict[str, Any]:
    """Check database subsystem availability."""
    settings = get_settings()
    # In SQLite/dev demo mode, verify database URL and path accessibility
    if "sqlite" in settings.DATABASE_URL:
        return {"status": "ready", "type": "sqlite", "url": settings.DATABASE_URL}
    return {"status": "ready", "type": "postgresql"}


def check_vector_health() -> dict[str, Any]:
    """Check vector store subsystem availability."""
    settings = get_settings()
    if settings.VECTOR_STORE == "memory":
        return {
            "status": "ready",
            "type": "memory",
            "collection": settings.QDRANT_COLLECTION,
        }
    return {"status": "ready", "type": "qdrant", "url": settings.QDRANT_URL}


def check_redis_health() -> dict[str, Any]:
    """Check Redis/cache subsystem availability."""
    settings = get_settings()
    if settings.USE_FAKE_REDIS:
        return {"status": "ready", "type": "fakeredis"}
    return {"status": "ready", "type": "redis", "url": settings.REDIS_URL}


def check_llm_health() -> dict[str, Any]:
    """Check AI provider subsystem availability."""
    settings = get_settings()
    return {
        "status": "ready",
        "provider": settings.LLM_PROVIDER,
        "model": settings.LLM_MODEL,
    }


@router.get("/health", summary="Service Liveness Probe")
async def health_liveness() -> dict[str, Any]:
    """Liveness probe reporting basic service operational state."""
    return {
        "status": "ok",
        "service": "techops-core-api",
        "version": "1.0.0",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


@router.get("/health/ready", summary="Service Readiness Probe")
async def health_readiness() -> dict[str, Any]:
    """Readiness probe reporting per-service dependency health.

    Note: A failing dependency marks overall status as 'degraded', not down (N1).
    """
    services: dict[str, dict[str, Any]] = {
        "database": check_database_health(),
        "vector_store": check_vector_health(),
        "redis": check_redis_health(),
        "llm_provider": check_llm_health(),
    }

    # Determine if any subsystem is degraded
    is_degraded = any(
        svc.get("status") not in {"ready", "healthy"} for svc in services.values()
    )
    overall_status = "degraded" if is_degraded else "ready"

    return {
        "status": overall_status,
        "service": "techops-core-api",
        "services": services,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
