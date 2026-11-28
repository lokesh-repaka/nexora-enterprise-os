"""Tests for Redis Token-Bucket Rate Limiter and RateLimitMiddleware (N6)."""

import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.core.redis import (
    TokenBucketRateLimiter,
    get_async_redis_client,
    reset_redis_client,
)
from backend.app.core.security import UserRole, create_access_token
from backend.app.middleware.rate_limit import RateLimitMiddleware


@pytest.fixture(autouse=True)
async def clear_redis():
    """Ensure clean Redis state before and after each test."""
    reset_redis_client()
    redis = await get_async_redis_client()
    await redis.flushdb()
    yield
    await redis.flushdb()
    reset_redis_client()


@pytest.mark.asyncio
async def test_token_bucket_initial_allow_and_consumption():
    """Verify rate limiter allows initial requests and depletes tokens accurately."""
    limiter = TokenBucketRateLimiter(rate_limit_per_minute=5)

    # 5 tokens available
    for i in range(5):
        allowed, remaining, retry_after = await limiter.check_rate_limit(
            "test_operator_1"
        )
        assert allowed is True
        assert remaining == 4 - i
        assert retry_after == 0

    # 6th request must be blocked
    allowed, remaining, retry_after = await limiter.check_rate_limit("test_operator_1")
    assert allowed is False
    assert remaining == 0
    assert retry_after > 0


@pytest.mark.asyncio
async def test_token_bucket_replenishment():
    """Verify tokens replenish over time according to fill_rate."""
    # 60 tokens per minute -> 1 token per second
    limiter = TokenBucketRateLimiter(rate_limit_per_minute=60)

    # Exhaust all tokens artificially
    redis = await get_async_redis_client()
    now = time.time()
    await redis.hset(
        "rate_limit:op_replenish",
        mapping={"tokens": "0.0", "last_updated": str(now - 3.0)},  # 3 seconds ago
    )

    # 3 seconds should replenish ~3 tokens
    allowed, remaining, retry_after = await limiter.check_rate_limit("op_replenish")
    assert allowed is True
    assert remaining >= 2
    assert retry_after == 0


@pytest.mark.asyncio
async def test_independent_key_rate_limits():
    """Verify different clients/operators have isolated token buckets."""
    limiter = TokenBucketRateLimiter(rate_limit_per_minute=2)

    # Operator 1 exhausts their 2 tokens
    assert (await limiter.check_rate_limit("operator_alpha"))[0] is True
    assert (await limiter.check_rate_limit("operator_alpha"))[0] is True
    assert (await limiter.check_rate_limit("operator_alpha"))[0] is False

    # Operator 2 is untouched and allowed
    assert (await limiter.check_rate_limit("operator_beta"))[0] is True
    assert (await limiter.check_rate_limit("operator_beta"))[0] is True
    assert (await limiter.check_rate_limit("operator_beta"))[0] is False


# Setup a dedicated test app with RateLimitMiddleware
sample_app = FastAPI()
sample_app.add_middleware(RateLimitMiddleware, rate_limit_per_minute=3)


@sample_app.get("/health")
async def health_endpoint():
    return {"status": "ok"}


@sample_app.get("/api/v1/test-resource")
async def resource_endpoint():
    return {"data": "resource_content"}


client = TestClient(sample_app)


def test_health_routes_bypass_rate_limiting():
    """Verify /health and system endpoints are exempt from rate limits."""
    for _ in range(10):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert "X-RateLimit-Limit" not in resp.headers


def test_rate_limit_middleware_429_enforcement():
    """Verify HTTP 429 Too Many Requests and rate limit headers."""
    # 3 allowed requests
    for i in range(3):
        resp = client.get("/api/v1/test-resource")
        assert resp.status_code == 200
        assert resp.headers["X-RateLimit-Limit"] == "3"
        assert resp.headers["X-RateLimit-Remaining"] == str(2 - i)

    # 4th request must receive 429
    blocked_resp = client.get("/api/v1/test-resource")
    assert blocked_resp.status_code == 429
    assert blocked_resp.headers["X-RateLimit-Limit"] == "3"
    assert blocked_resp.headers["X-RateLimit-Remaining"] == "0"
    assert "Retry-After" in blocked_resp.headers
    assert int(blocked_resp.headers["Retry-After"]) >= 1

    body = blocked_resp.json()
    assert "Rate limit exceeded" in body["detail"]
    assert "retry_after" in body


def test_authenticated_operator_rate_limiting():
    """Verify rate limits isolate per authenticated user identity."""
    token_op1 = create_access_token(
        subject="op-101",
        email="operator1@techopscorp.com",
        role=UserRole.OPERATOR,
    )
    token_op2 = create_access_token(
        subject="op-102",
        email="operator2@techopscorp.com",
        role=UserRole.OPERATOR,
    )

    headers_1 = {"Authorization": f"Bearer {token_op1}"}
    headers_2 = {"Authorization": f"Bearer {token_op2}"}

    # Op 1 uses 3 requests
    for _ in range(3):
        assert client.get("/api/v1/test-resource", headers=headers_1).status_code == 200

    # Op 1 blocked
    assert client.get("/api/v1/test-resource", headers=headers_1).status_code == 429

    # Op 2 still has quota
    assert client.get("/api/v1/test-resource", headers=headers_2).status_code == 200
