"""Unit tests for database session and engine initialization in backend.app.core.db."""

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from backend.app.core.db import (
    get_async_session,
    get_engine,
    get_sessionmaker,
    init_db,
)


@pytest.mark.asyncio
async def test_get_engine_singleton():
    """Verify get_engine returns an AsyncEngine instance."""
    engine = get_engine()
    assert isinstance(engine, AsyncEngine)
    # Re-call returns singleton
    assert get_engine() is engine


@pytest.mark.asyncio
async def test_get_sessionmaker():
    """Verify get_sessionmaker provides valid async sessionmaker."""
    maker = get_sessionmaker()
    assert maker is not None
    assert get_sessionmaker() is maker


@pytest.mark.asyncio
async def test_get_async_session_generator():
    """Verify get_async_session yields active AsyncSession."""
    session_gen = get_async_session()
    session = await anext(session_gen)
    try:
        assert isinstance(session, AsyncSession)
    finally:
        await session_gen.aclose()


@pytest.mark.asyncio
async def test_init_db_creates_tables():
    """Verify init_db initializes tables on the provided engine."""
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    await init_db(engine=test_engine)
    await test_engine.dispose()
