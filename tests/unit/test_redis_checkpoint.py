"""Unit tests for RedisSaver checkpointer and OrgFactsLoader (Phase 8 Task P8-2).

Proves F18: Working state persistence in Redis and organization facts loading for enterprise grounding.
Enforces:
1. LangGraph StateGraph checkpointer compatibility via BaseCheckpointSaver.
2. Seamless execution offline using fakeredis.
3. Strongly typed Pydantic parsing of sample_data/org_facts.json.
"""

from pathlib import Path

import pytest
from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from memory.checkpoint import RedisSaver
from memory.org_facts import OrgFacts, OrgFactsLoader, load_org_facts


class SampleGraphState(TypedDict):
    """Simple state schema for checkpointer validation."""

    count: int
    step: str


def test_org_facts_loader_parses_sample_data():
    """Verify load_org_facts accurately parses sample_data/org_facts.json into OrgFacts model."""
    facts = load_org_facts()

    assert isinstance(facts, OrgFacts)
    assert facts.company.name == "TechOps Corp"
    assert facts.company.domain == "techopscorp.com"
    assert facts.company.founded_year == 2021
    assert facts.leadership.cto == "Marcus Vance"

    # Products verification
    assert len(facts.products) >= 2
    auto_ops = facts.get_product("AUTO-OPS")
    assert auto_ops is not None
    assert "Inbound email triage" in auto_ops.features[0]

    devops = facts.get_product("DEVOPS-AGENT")
    assert devops is not None

    # Compliance verification
    assert facts.compliance_and_security.soc2_type_2.certified is True
    assert facts.compliance_and_security.identity_and_access.scim.startswith(
        "Okta SCIM 2.0"
    )
    assert "operator" in facts.compliance_and_security.identity_and_access.rbac

    # Commercials & Pricing verification
    assert facts.pricing_and_commercials.currency == "USD"
    tier1 = facts.get_pricing_tier("tier_1_enterprise")
    assert tier1 is not None
    assert tier1.min_annual_commitment == 48000.00
    assert tier1.sla.startswith("99.99% uptime")

    # Governance rules verification
    assert facts.governance_rules.hitl_deal_threshold == 25000.00
    assert facts.governance_rules.hitl_expiry_hours == 48
    assert facts.governance_rules.min_confidence_threshold == 0.90


def test_org_facts_helper_queries_and_semantic_records():
    """Verify OrgFacts query accessors and conversion to semantic memory records."""
    loader = OrgFactsLoader()
    facts = loader.load()

    # Product lookup case-insensitivity
    assert loader.get_product("auto-ops") is not None
    assert loader.get_product("NON-EXISTENT") is None

    # Tier lookup
    assert loader.get_pricing_tier("tier_2_growth") is not None
    assert loader.get_pricing_tier("non-existent") is None

    # Semantic chunks generation
    chunks = facts.to_semantic_records()
    assert len(chunks) >= 4

    doc_ids = [c.doc_id for c in chunks]
    assert "org_facts_company" in doc_ids
    assert "org_facts_products" in doc_ids
    assert "org_facts_compliance" in doc_ids
    assert "org_facts_pricing" in doc_ids

    # Citation formatting
    for chunk in chunks:
        token = chunk.to_citation_token()
        assert token.startswith("[org_facts_")
        assert token.endswith("]")


def test_org_facts_missing_file_raises_error(tmp_path: Path):
    """Verify loading a missing file raises FileNotFoundError."""
    missing_path = tmp_path / "does_not_exist.json"
    with pytest.raises(FileNotFoundError):
        load_org_facts(missing_path)


def test_redis_saver_sync_checkpoint_crud(fake_redis):
    """Verify synchronous checkpoint creation, retrieval, and deletion using RedisSaver."""
    saver = RedisSaver(redis_client=fake_redis)

    config = {"configurable": {"thread_id": "thread-sync-001"}}

    # Initial get on empty thread
    tuple_none = saver.get_tuple(config)
    assert tuple_none is None

    # Put a checkpoint
    checkpoint = {
        "v": 1,
        "id": "chk-001",
        "ts": "2026-11-30T10:00:00Z",
        "channel_values": {"count": 1, "step": "init"},
        "channel_versions": {"count": 1, "step": 1},
        "versions_seen": {},
    }
    metadata = {"source": "input", "step": 0, "writes": {}, "parents": {}}
    new_versions = {"count": 1, "step": 1}

    updated_config = saver.put(config, checkpoint, metadata, new_versions)
    assert updated_config["configurable"]["checkpoint_id"] == "chk-001"

    # Retrieve saved checkpoint
    retrieved = saver.get_tuple(config)
    assert retrieved is not None
    assert retrieved.checkpoint["id"] == "chk-001"
    assert retrieved.checkpoint["channel_values"]["count"] == 1
    assert retrieved.checkpoint["channel_values"]["step"] == "init"

    # List checkpoints
    items = list(saver.list(config))
    assert len(items) == 1
    assert items[0].checkpoint["id"] == "chk-001"

    # Delete thread
    saver.delete_thread("thread-sync-001")
    assert saver.get_tuple(config) is None


@pytest.mark.asyncio
async def test_redis_saver_async_checkpoint_crud(fake_async_redis):
    """Verify asynchronous aput, aget_tuple, and adelete_thread operations."""
    saver = RedisSaver(redis_client=fake_async_redis)

    config = {"configurable": {"thread_id": "thread-async-001"}}

    checkpoint = {
        "v": 1,
        "id": "chk-async-001",
        "ts": "2026-11-30T11:00:00Z",
        "channel_values": {"count": 42, "step": "async_node"},
        "channel_versions": {"count": 2, "step": 2},
        "versions_seen": {},
    }
    metadata = {"source": "loop", "step": 1, "writes": {}, "parents": {}}
    new_versions = {"count": 2, "step": 2}

    updated_config = await saver.aput(config, checkpoint, metadata, new_versions)
    assert updated_config["configurable"]["checkpoint_id"] == "chk-async-001"

    retrieved = await saver.aget_tuple(config)
    assert retrieved is not None
    assert retrieved.checkpoint["id"] == "chk-async-001"
    assert retrieved.checkpoint["channel_values"]["count"] == 42

    # Async list
    tuples = []
    async for item in saver.alist(config):
        tuples.append(item)
    assert len(tuples) == 1

    await saver.adelete_thread("thread-async-001")
    assert await saver.aget_tuple(config) is None


def test_redis_saver_langgraph_state_machine_integration(fake_redis):
    """Verify compiled LangGraph state machine executes and checkpoints state using RedisSaver."""
    saver = RedisSaver(redis_client=fake_redis)

    def node_increment(state: SampleGraphState) -> SampleGraphState:
        return {"count": state["count"] + 1, "step": "incremented"}

    def node_double(state: SampleGraphState) -> SampleGraphState:
        return {"count": state["count"] * 2, "step": "doubled"}

    builder = StateGraph(SampleGraphState)
    builder.add_node("increment", node_increment)
    builder.add_node("double", node_double)

    builder.add_edge(START, "increment")
    builder.add_edge("increment", "double")
    builder.add_edge("double", END)

    # Compile graph with RedisSaver
    graph = builder.compile(checkpointer=saver)

    thread_config = {"configurable": {"thread_id": "session-graph-999"}}

    # Execute graph: 5 -> +1 = 6 -> *2 = 12
    result = graph.invoke({"count": 5, "step": "start"}, config=thread_config)

    assert result["count"] == 12
    assert result["step"] == "doubled"

    # Verify state was checkpointed in Redis
    latest_tuple = saver.get_tuple(thread_config)
    assert latest_tuple is not None
    assert latest_tuple.checkpoint["channel_values"]["count"] == 12
    assert latest_tuple.checkpoint["channel_values"]["step"] == "doubled"
