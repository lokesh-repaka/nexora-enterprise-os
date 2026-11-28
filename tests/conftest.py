"""Global pytest configuration and offline testing fixtures (N1, N4)."""

from collections.abc import AsyncGenerator, Generator
from typing import Any

import fakeredis
import fakeredis.aioredis
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.testclient import TestClient

from backend.app.core.config import get_settings
from backend.app.core.llm import (
    FakeChatModel,
    FakeEmbeddings,
    get_embedding_model,
    get_llm,
)
from backend.app.main import create_app
from backend.app.models.base import Base
from tests.mocks.mock_mcp_broker import get_mock_mcp_broker
from tests.mocks.mock_vector_store import InMemoryVectorStore


@pytest.fixture(autouse=True)
def offline_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Enforce strict offline configuration flags across all unit and API tests."""
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "fake")
    monkeypatch.setenv("VECTOR_STORE", "memory")
    monkeypatch.setenv("USE_FAKE_REDIS", "true")
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    # Reset cached settings so environment changes take immediate effect
    get_settings.cache_clear()


@pytest.fixture
def fake_llm() -> FakeChatModel:
    """Provide offline FakeChatModel executing with zero network calls."""
    model = get_llm(provider="fake")
    assert isinstance(model, FakeChatModel)
    return model


@pytest.fixture
def fake_embeddings() -> FakeEmbeddings:
    """Provide offline FakeEmbeddings returning 1536-dimensional vectors."""
    embeddings = get_embedding_model(provider="fake")
    assert isinstance(embeddings, FakeEmbeddings)
    return embeddings


@pytest.fixture
def in_memory_vector_store(fake_embeddings: FakeEmbeddings) -> InMemoryVectorStore:
    """Provide initialized in-memory vector store for offline RAG retrieval testing."""
    return InMemoryVectorStore(embedding_model=fake_embeddings)


@pytest.fixture
def fake_redis() -> Generator[fakeredis.FakeRedis, None, None]:
    """Provide synchronous fake Redis client."""
    client = fakeredis.FakeRedis(decode_responses=True)
    yield client
    client.flushall()


@pytest_asyncio.fixture
async def fake_async_redis() -> AsyncGenerator[fakeredis.aioredis.FakeRedis, None]:
    """Provide asynchronous fake Redis client."""
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield client
    await client.flushall()


@pytest_asyncio.fixture
async def sqlite_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide isolated in-memory SQLite async database session with automatic teardown."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, expire_on_commit=False)

    async with session_factory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture
def test_client() -> Generator[TestClient, None, None]:
    """Provide TestClient for the FastAPI application."""
    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def mock_mcp_broker() -> dict[str, Any]:
    """Provide mock MCP broker adapters (Salesforce, Calendar, Tavily, Email)."""
    return get_mock_mcp_broker()
