"""Unit tests validating the 100% offline pytest test harness (N1, N4)."""

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import text

from backend.app.core.config import get_settings


def test_offline_env_enforcement():
    """Verify autouse fixture enforces offline environment configuration."""
    settings = get_settings()
    assert settings.LLM_PROVIDER == "fake"
    assert settings.EMBEDDING_PROVIDER == "fake"
    assert settings.VECTOR_STORE == "memory"
    assert settings.USE_FAKE_REDIS is True


def test_fake_llm_fixture(fake_llm):
    """Verify fake_llm fixture executes offline and returns valid message objects."""
    res = fake_llm.invoke([HumanMessage(content="Explain Okta SCIM integration")])
    assert isinstance(res, AIMessage)
    assert len(res.content) > 0


def test_fake_embeddings_fixture(fake_embeddings):
    """Verify fake_embeddings fixture generates normalized 1536-dimensional vectors."""
    vec = fake_embeddings.embed_query("SOC-2 audit checklist")
    assert isinstance(vec, list)
    assert len(vec) == 1536
    assert all(isinstance(v, float) for v in vec)


def test_in_memory_vector_store_fixture(in_memory_vector_store):
    """Verify in-memory vector store upsert and similarity search operate offline."""
    docs = [
        "TechOps Corp complies with SOC-2 Type II standards [compliance:soc2:scope].",
        "Enterprise tier pricing rate card is $30 per user per month [pricing:enterprise:rate].",
        "Standard SLA guarantees 99.9% uptime for cloud deployments [sla:uptime:guarantee].",
    ]
    metadatas = [
        {"doc_id": "soc2_summary", "section": "scope"},
        {"doc_id": "enterprise_rate_card", "section": "tier_3"},
        {"doc_id": "service_level_agreement", "section": "sla_core"},
    ]

    doc_ids = in_memory_vector_store.add_texts(docs, metadatas=metadatas)
    assert len(doc_ids) == 3

    # Similarity search query
    results = in_memory_vector_store.similarity_search("SOC-2 compliance details", k=2)
    assert len(results) == 2
    top_doc = results[0]
    assert "SOC-2" in top_doc["text"]
    assert top_doc["metadata"]["doc_id"] == "soc2_summary"


def test_fake_redis_fixture(fake_redis):
    """Verify fake_redis synchronous fixture executes key-value caching offline."""
    fake_redis.set("session:test_001", "active")
    assert fake_redis.get("session:test_001") == "active"
    fake_redis.incr("rate_limit:operator_1")
    assert int(fake_redis.get("rate_limit:operator_1")) == 1


@pytest.mark.asyncio
async def test_fake_async_redis_fixture(fake_async_redis):
    """Verify fake_async_redis asynchronous fixture executes async caching offline."""
    await fake_async_redis.set("async_state:session_10", "processing")
    val = await fake_async_redis.get("async_state:session_10")
    assert val == "processing"


@pytest.mark.asyncio
async def test_sqlite_async_session_fixture(sqlite_session):
    """Verify sqlite_session fixture provides isolated async transactional execution."""
    result = await sqlite_session.execute(text("SELECT 1 AS alive"))
    row = result.scalar_one()
    assert row == 1


def test_mock_mcp_broker_fixture(mock_mcp_broker):
    """Verify mock_mcp_broker provides offline adapters for all external enterprise tools."""
    assert "salesforce" in mock_mcp_broker
    assert "calendar" in mock_mcp_broker
    assert "tavily" in mock_mcp_broker
    assert "email" in mock_mcp_broker

    # Test mock Salesforce deduplication
    contact = mock_mcp_broker["salesforce"].query_contact("vp@enterprise.com")
    assert contact["email"] == "vp@enterprise.com"

    # Test mock Calendar free/busy
    slots = mock_mcp_broker["calendar"].get_available_slots("America/New_York")
    assert len(slots) > 0

    # Test mock Tavily firmographics
    research = mock_mcp_broker["tavily"].search_firmographics("acme.com")
    assert research["domain"] == "acme.com"

    # Test mock Email Gateway
    dispatch_res = mock_mcp_broker["email"].send_email(
        "vp@enterprise.com", "Subject", "Body"
    )
    assert dispatch_res["status"] == "sent"
