"""Redis client abstraction and Token-Bucket Rate Limiter implementation (N6)."""

import math
import time
from typing import Any

import fakeredis.aioredis
import redis.asyncio as aioredis

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)

# Global singleton client instance
_async_redis_client: Any | None = None


async def get_async_redis_client() -> Any:
    """Retrieve or initialize the asynchronous Redis client singleton."""
    global _async_redis_client
    if _async_redis_client is not None:
        return _async_redis_client

    settings = get_settings()
    if settings.USE_FAKE_REDIS:
        logger.debug("Initializing in-memory fakeredis.aioredis client")
        _async_redis_client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    else:
        logger.debug("Connecting to live Redis", extra={"url": settings.REDIS_URL})
        _async_redis_client = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
        )

    return _async_redis_client


def set_async_redis_client(client: Any) -> None:
    """Override the Redis client singleton for testing purposes."""
    global _async_redis_client
    _async_redis_client = client


def reset_redis_client() -> None:
    """Reset the Redis client singleton instance."""
    global _async_redis_client
    _async_redis_client = None


class TokenBucketRateLimiter:
    """Token-bucket rate limiter backed by Redis for multi-worker distributed tracking (N6).

    Capacity (burst limit) = rate_limit_per_minute.
    Fill rate = capacity / 60.0 tokens per second.
    """

    def __init__(
        self,
        redis_client: Any | None = None,
        rate_limit_per_minute: int | None = None,
        key_prefix: str = "rate_limit",
    ) -> None:
        self._redis = redis_client
        self._rate_limit = rate_limit_per_minute
        self._prefix = key_prefix

    async def _get_client(self) -> Any:
        if self._redis is not None:
            return self._redis
        return await get_async_redis_client()

    async def check_rate_limit(
        self,
        identifier: str,
        cost: float = 1.0,
    ) -> tuple[bool, int, int]:
        """Check if request is permitted under token bucket algorithm.

        Args:
            identifier: Unique client or operator ID (e.g. user:op-101 or ip:1.2.3.4).
            cost: Tokens required for this request (default 1.0).

        Returns:
            Tuple of (allowed: bool, remaining_tokens: int, retry_after_seconds: int).
        """
        settings = get_settings()
        capacity = float(self._rate_limit or settings.RATE_LIMIT_PER_MINUTE)
        fill_rate = capacity / 60.0  # Tokens added per second
        now = time.time()
        redis_key = f"{self._prefix}:{identifier}"

        client = await self._get_client()

        # Retrieve current bucket state
        data = await client.hgetall(redis_key)
        if not data or "tokens" not in data:
            tokens = capacity
            last_updated = now
        else:
            try:
                prev_tokens = float(data.get("tokens", capacity))
                prev_last_updated = float(data.get("last_updated", now))
            except (ValueError, TypeError):
                prev_tokens = capacity
                prev_last_updated = now

            delta = max(0.0, now - prev_last_updated)
            tokens = min(capacity, prev_tokens + delta * fill_rate)
            last_updated = now

        if tokens >= cost:
            tokens -= cost
            await client.hset(
                redis_key,
                mapping={
                    "tokens": f"{tokens:.4f}",
                    "last_updated": f"{last_updated:.4f}",
                },
            )
            # Expire bucket key after 2 minutes of inactivity
            await client.expire(redis_key, 120)
            remaining = math.floor(tokens)
            return True, remaining, 0
        else:
            missing = cost - tokens
            retry_after = (
                max(1, math.ceil(missing / fill_rate)) if fill_rate > 0 else 60
            )
            return False, 0, retry_after
