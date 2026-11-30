"""Unit and integration tests for LangGraph StateGraph builder (Phase 10 Task P10-1).

Proves F1-F20:
- Hierarchical Supervisor LangGraph topology with all 12 specialist nodes.
- Authoritative GRAPH_NODES and GRAPH_EDGES contracts matching frontend OCC assumptions.
- Conditional routing: SPAM gating, HITL approval gate, and rejection short-circuiting.
- Durable pause-and-resume checkpointer integration (RedisSaver / MemorySaver) with interrupt_before=["hitl_wait"].
- 100% offline test execution with fake LLMs, mock MCP adapters, and in-memory stores.
"""

from unittest.mock import MagicMock

import pytest
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver

from agents.graph import (
    GRAPH_EDGES,
    GRAPH_NODES,
    build_graph,
    route_hitl_wait,
    route_intake,
    route_policy_eval,
)
from agents.state import AgentState, create_initial_agent_state
from memory.checkpoint import RedisSaver
from memory.service import MemoryService
from rag.citation import KnowledgeCitation
from rag.retriever import HybridRetriever, RetrievalResult

# --- Fixtures ---


@pytest.fixture
def base_inquiry_state() -> AgentState:
    """Create realistic inbound inquiry state for TechOps Corp."""
    state = create_initial_agent_state(
        task_id="task_graph_001",
        session_id="session_graph_001",
        sender="alex.chen@cloudtech.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM",
        body="Hi TechOps team, We are evaluating Nexora for our 800-seat engineering org. We need SOC-2 Type II report and Okta SCIM provisioning.",
    )
    return state


# --- 1. Graph Shape & Frontend Contract Tests ---


def test_graph_shape_matches_frontend_assumptions() -> None:
    """Verify GRAPH_NODES has exactly 12 authoritative nodes in canonical order."""
    expected_nodes = [
        "intake_classify",
        "research_enrichment",
        "crm_lookup",
        "knowledge_retrieval",
        "lead_qualification",
        "response_generator",
        "document_generate",
        "policy_eval",
        "hitl_wait",
        "dispatch_sync",
        "followup_schedule",
        "audit_close",
    ]
    assert GRAPH_NODES == expected_nodes
    assert len(GRAPH_NODES) == 12

    # Verify essential edges exist in GRAPH_EDGES
    assert ("__start__", "intake_classify") in GRAPH_EDGES
    assert ("intake_classify", "research_enrichment") in GRAPH_EDGES
    assert ("intake_classify", "audit_close") in GRAPH_EDGES
    assert ("research_enrichment", "crm_lookup") in GRAPH_EDGES
    assert ("crm_lookup", "knowledge_retrieval") in GRAPH_EDGES
    assert ("knowledge_retrieval", "lead_qualification") in GRAPH_EDGES
    assert ("lead_qualification", "response_generator") in GRAPH_EDGES
    assert ("response_generator", "document_generate") in GRAPH_EDGES
    assert ("document_generate", "policy_eval") in GRAPH_EDGES
    assert ("policy_eval", "hitl_wait") in GRAPH_EDGES
    assert ("policy_eval", "dispatch_sync") in GRAPH_EDGES
    assert ("hitl_wait", "dispatch_sync") in GRAPH_EDGES
    assert ("hitl_wait", "audit_close") in GRAPH_EDGES
    assert ("dispatch_sync", "followup_schedule") in GRAPH_EDGES
    assert ("followup_schedule", "audit_close") in GRAPH_EDGES
    assert ("audit_close", "__end__") in GRAPH_EDGES


def test_build_graph_structure_and_nodes() -> None:
    """Verify build_graph registers all 12 nodes, entrypoint, and checkpointer."""
    checkpointer = MemorySaver()
    app = build_graph(checkpointer=checkpointer)

    # In LangGraph CompiledStateGraph, nodes are stored in app.nodes
    for node_name in GRAPH_NODES:
        assert node_name in app.nodes, f"Node {node_name} missing from compiled graph"

    assert isinstance(app.checkpointer, BaseCheckpointSaver)


# --- 2. Deterministic Conditional Routing Unit Tests ---


def test_route_intake_spam_vs_clean() -> None:
    """Verify route_intake sends spam to audit_close and clean emails to research_enrichment."""
    clean_state: AgentState = {"is_spam": False, "workflow_status": "RUNNING"}  # type: ignore[typeddict-item]
    assert route_intake(clean_state) == "research_enrichment"

    spam_flag_state: AgentState = {"is_spam": True, "workflow_status": "RUNNING"}  # type: ignore[typeddict-item]
    assert route_intake(spam_flag_state) == "audit_close"

    spam_status_state: AgentState = {
        "is_spam": False,
        "workflow_status": "ARCHIVED_SPAM",
    }  # type: ignore[typeddict-item]
    assert route_intake(spam_status_state) == "audit_close"


def test_route_policy_eval_hitl_vs_autonomous() -> None:
    """Verify route_policy_eval sends high-risk inquiries to hitl_wait and clean to dispatch_sync."""
    hitl_state: AgentState = {"requires_hitl": True}  # type: ignore[typeddict-item]
    assert route_policy_eval(hitl_state) == "hitl_wait"

    auto_state: AgentState = {"requires_hitl": False}  # type: ignore[typeddict-item]
    assert route_policy_eval(auto_state) == "dispatch_sync"

    default_state: AgentState = {}  # type: ignore[typeddict-item]
    assert route_policy_eval(default_state) == "dispatch_sync"


def test_route_hitl_wait_approved_vs_rejected() -> None:
    """Verify route_hitl_wait sends approved reviews to dispatch_sync and rejected to audit_close."""
    approved_state: AgentState = {"hitl_status": "APPROVED"}  # type: ignore[typeddict-item]
    assert route_hitl_wait(approved_state) == "dispatch_sync"

    modified_state: AgentState = {"hitl_status": "MODIFIED"}  # type: ignore[typeddict-item]
    assert route_hitl_wait(modified_state) == "dispatch_sync"

    rejected_state: AgentState = {"hitl_status": "REJECTED"}  # type: ignore[typeddict-item]
    assert route_hitl_wait(rejected_state) == "audit_close"

    workflow_rejected: AgentState = {"workflow_status": "REJECTED"}  # type: ignore[typeddict-item]
    assert route_hitl_wait(workflow_rejected) == "audit_close"


# --- 3. End-to-End Workflow Execution Integration Tests ---


@pytest.mark.asyncio
async def test_graph_execution_spam_short_circuit(tmp_path) -> None:
    """Verify an inbound spam inquiry routes directly from intake_classify to audit_close."""
    mem_service = MemoryService()
    checkpointer = MemorySaver()

    app = build_graph(
        checkpointer=checkpointer,
        memory_service=mem_service,
        storage_dir=tmp_path,
    )

    spam_state = create_initial_agent_state(
        task_id="task_spam_graph_001",
        session_id="session_spam_graph_001",
        sender="crypto-bot@free-airdrop.xyz",
        recipient="sales@techopscorp.com",
        subject="Get free crypto now!",
        body="Click here for 5000% bonus wire money free bitcoin!",
    )

    config = {"configurable": {"thread_id": "thread_spam_001"}}
    final_state = await app.ainvoke(spam_state, config=config)

    assert final_state["is_spam"] is True
    assert final_state["workflow_status"] == "ARCHIVED_SPAM"

    history = final_state.get("node_history", [])
    assert "intake_classify" in history
    assert "audit_close" in history
    # Bypassed nodes:
    assert "research_enrichment" not in history
    assert "crm_lookup" not in history
    assert "lead_qualification" not in history
    assert "dispatch_sync" not in history


@pytest.mark.asyncio
async def test_graph_execution_autonomous_clean_inquiry(tmp_path) -> None:
    """Verify clean inquiry bypassing HITL flows straight through to dispatch and completion."""
    mem_service = MemoryService()
    checkpointer = MemorySaver()

    # Starter inquiry (low deal value $3,600 <= $25k), positive sentiment, no discount -> requires_hitl=False
    clean_inquiry = create_initial_agent_state(
        task_id="task_auto_clean_001",
        session_id="session_auto_clean_001",
        sender="developer@gmail.com",
        recipient="sales@techopscorp.com",
        subject="Starter plan questions",
        body="Hi TechOps, I want to evaluate the starter plan for my personal project.",
    )
    clean_inquiry["sentiment"] = "POSITIVE"
    clean_inquiry["urgency"] = "MEDIUM"

    mock_retriever = MagicMock(spec=HybridRetriever)
    mock_citation = KnowledgeCitation(
        doc_id="pricing:catalog",
        section="starter",
        chunk_id="chunk_001",
        content="Starter plan pricing is $300/month with annual billing.",
        score=0.95,
    )
    mock_retriever.retrieve_with_gap_check.return_value = RetrievalResult(
        query="Starter plan questions",
        citations=[mock_citation],
        top_score=0.95,
        has_knowledge_gap=False,
        gap_reason=None,
    )

    app = build_graph(
        checkpointer=checkpointer,
        memory_service=mem_service,
        retriever=mock_retriever,
        storage_dir=tmp_path,
    )

    config = {"configurable": {"thread_id": "thread_auto_001"}}
    final_state = await app.ainvoke(clean_inquiry, config=config)

    assert final_state["workflow_status"] == "COMPLETED"
    assert final_state["requires_hitl"] is False
    assert final_state["email_sent"] is True

    history = final_state.get("node_history", [])
    assert "intake_classify" in history
    assert "research_enrichment" in history
    assert "crm_lookup" in history
    assert "knowledge_retrieval" in history
    assert "lead_qualification" in history
    assert "response_generator" in history
    assert "document_generate" in history
    assert "policy_eval" in history
    assert "dispatch_sync" in history
    assert "followup_schedule" in history
    assert "audit_close" in history


@pytest.mark.asyncio
async def test_graph_execution_hitl_pause_and_resumption(
    base_inquiry_state: AgentState,
    fake_redis,
    tmp_path,
) -> None:
    """Verify high-stakes inquiry interrupts before hitl_wait, checkpoints in RedisSaver, and resumes cleanly."""
    mem_service = MemoryService()
    saver = RedisSaver(redis_client=fake_redis)

    # Force HITL trigger: deal size > $25k or custom discount or explicit request
    base_inquiry_state["body"] = (
        "We need a 30% custom enterprise discount on a $60,000 deployment."
    )
    base_inquiry_state["intent"] = "ENTERPRISE_INQUIRY"

    app = build_graph(
        checkpointer=saver,
        interrupt_before=["hitl_wait"],
        memory_service=mem_service,
        storage_dir=tmp_path,
    )

    thread_id = "thread_hitl_flow_001"
    config = {"configurable": {"thread_id": thread_id}}

    # 1. First execution: should run up to policy_eval and pause before hitl_wait
    paused_state = await app.ainvoke(base_inquiry_state, config=config)

    # Verify it stopped at policy_eval and requires_hitl is True
    assert paused_state.get("requires_hitl") is True
    assert "policy_eval" in paused_state.get("node_history", [])
    assert "hitl_wait" not in paused_state.get("node_history", [])
    assert "dispatch_sync" not in paused_state.get("node_history", [])

    # Verify state was checkpointed in Redis and next node is hitl_wait
    tuple_state = await saver.aget_tuple(config)
    assert tuple_state is not None
    snapshot = await app.aget_state(config)
    assert snapshot.next == ("hitl_wait",)

    # 2. Operator reviews and approves in OCC, applying an edited draft
    approved_updates = {
        "hitl_status": "APPROVED",
        "human_edited_draft": "Hello Alex, Your approved enterprise terms are ready.",
    }
    # Update the thread state with human approval
    await app.aupdate_state(config, approved_updates)

    # 3. Resume graph execution from checkpoint
    resumed_final = await app.ainvoke(None, config=config)

    assert resumed_final["workflow_status"] == "COMPLETED"
    final_history = resumed_final.get("node_history", [])
    assert "hitl_wait" in final_history
    assert "dispatch_sync" in final_history
    assert "followup_schedule" in final_history
    assert "audit_close" in final_history


@pytest.mark.asyncio
async def test_graph_execution_hitl_rejection(
    base_inquiry_state: AgentState,
    fake_redis,
    tmp_path,
) -> None:
    """Verify operator rejection routes from hitl_wait directly to audit_close, bypassing dispatch."""
    mem_service = MemoryService()
    saver = RedisSaver(redis_client=fake_redis)

    base_inquiry_state["body"] = "We need custom enterprise pricing and 50% discount."
    base_inquiry_state["intent"] = "ENTERPRISE_INQUIRY"

    app = build_graph(
        checkpointer=saver,
        interrupt_before=["hitl_wait"],
        memory_service=mem_service,
        storage_dir=tmp_path,
    )

    thread_id = "thread_hitl_reject_001"
    config = {"configurable": {"thread_id": thread_id}}

    # 1. First execution pauses before hitl_wait
    paused_state = await app.ainvoke(base_inquiry_state, config=config)
    assert paused_state.get("requires_hitl") is True

    # 2. Operator rejects inquiry in OCC
    rejection_updates = {
        "hitl_status": "REJECTED",
        "workflow_status": "REJECTED",
        "human_review_notes": "Rejected due to unapproved discount terms.",
    }
    await app.aupdate_state(config, rejection_updates)

    # 3. Resume graph execution from checkpoint
    resumed_final = await app.ainvoke(None, config=config)

    assert resumed_final["workflow_status"] == "REJECTED"
    final_history = resumed_final.get("node_history", [])
    assert "hitl_wait" in final_history
    assert "audit_close" in final_history
    # Bypassed dispatch nodes:
    assert "dispatch_sync" not in final_history
    assert "followup_schedule" not in final_history
    assert resumed_final.get("email_sent") is False
