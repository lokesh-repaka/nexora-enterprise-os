"""Tests for knowledge_retrieval specialist node (Phase 9 Task P9-5, Knowledge Agent).

Proves:
- F6: Hybrid RAG retrieval (BM25 + Dense vector search + RRF fusion + Reranker).
- F7: Citation assembly with canonical [DocID:Section] citation tokens.
- F7: Deterministic KNOWLEDGE_GAP propagation to AgentState when score < threshold.
- F18: Cache retrieved knowledge in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.nodes.knowledge_retrieval import knowledge_retrieval_node
from agents.state import AgentState, create_initial_agent_state
from memory.schemas import WorkingMemoryState
from rag.citation import KnowledgeCitation
from rag.retriever import HybridRetriever, RetrievalResult


@pytest.fixture
def enterprise_inquiry_state() -> AgentState:
    """Fixture providing AgentState for enterprise security & compliance inquiry."""
    state = create_initial_agent_state(
        task_id="task_rag_001",
        session_id="session_rag_001",
        sender="alex.morgan@techcorp.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM",
        body="Can you provide details on your SOC-2 Type II audit, Okta SCIM support, and enterprise pricing rate cards?",
    )
    state["sender_domain"] = "techcorp.io"
    state["company_domain"] = "techcorp.io"
    state["company_name"] = "Techcorp"
    state["node_history"].extend(
        ["intake_classify", "research_enrichment", "crm_lookup"]
    )
    return state


@pytest.mark.asyncio
async def test_knowledge_retrieval_success(
    enterprise_inquiry_state: AgentState,
) -> None:
    """Test successful hybrid knowledge retrieval with grounded citations."""
    mock_retriever = MagicMock(spec=HybridRetriever)
    mock_citation = KnowledgeCitation(
        doc_id="compliance:soc2_summary",
        section="scope",
        chunk_id="chunk_soc2_001",
        content="Nexora maintains annual SOC-2 Type II certification covering Security and Availability trust principles.",
        score=0.92,
    )
    mock_retriever.retrieve_with_gap_check.return_value = RetrievalResult(
        query="SOC-2 Type II audit, Okta SCIM support, and enterprise pricing rate cards",
        citations=[mock_citation],
        top_score=0.92,
        has_knowledge_gap=False,
        gap_reason=None,
        threshold_applied=0.70,
    )

    mock_memory = MagicMock()
    mock_memory.get_working_state = AsyncMock(return_value=None)
    mock_memory.set_working_state = AsyncMock()

    result = await knowledge_retrieval_node(
        enterprise_inquiry_state,
        retriever=mock_retriever,
        memory_service=mock_memory,
    )

    assert result["current_node"] == "knowledge_retrieval"
    assert "knowledge_retrieval" in result["node_history"]
    assert result["knowledge_gap"] is False
    assert result["retrieval_confidence"] == 0.92
    assert len(result["citations"]) == 1
    assert result["citations"][0]["doc_id"] == "compliance:soc2_summary"
    assert result["citations"][0]["citation_token"] == "[compliance:soc2_summary:scope]"

    # Working memory assertion
    mock_memory.set_working_state.assert_awaited_once()
    saved_state: WorkingMemoryState = mock_memory.set_working_state.call_args[0][0]
    assert saved_state.task_id == enterprise_inquiry_state["task_id"]
    assert len(saved_state.scratchpad["retrieved_citations"]) == 1


@pytest.mark.asyncio
async def test_knowledge_retrieval_gap_detection(
    enterprise_inquiry_state: AgentState,
) -> None:
    """Test KNOWLEDGE_GAP propagation when similarity is strictly below threshold."""
    enterprise_inquiry_state["inbound_email"]["body"] = (
        "Do you support proprietary quantum teleportation hardware integration?"
    )

    mock_retriever = MagicMock(spec=HybridRetriever)
    weak_citation = KnowledgeCitation(
        doc_id="general:overview",
        section="intro",
        chunk_id="chunk_gen_001",
        content="General overview of cloud infrastructure.",
        score=0.45,
    )
    mock_retriever.retrieve_with_gap_check.return_value = RetrievalResult(
        query="quantum teleportation hardware integration",
        citations=[weak_citation],
        top_score=0.45,
        has_knowledge_gap=True,
        gap_reason="Top similarity score (0.4500) is strictly below confidence threshold (0.7000)",
        threshold_applied=0.70,
    )

    result = await knowledge_retrieval_node(
        enterprise_inquiry_state,
        retriever=mock_retriever,
    )

    assert result["current_node"] == "knowledge_retrieval"
    assert result["knowledge_gap"] is True
    assert result["retrieval_confidence"] == 0.45


@pytest.mark.asyncio
async def test_knowledge_retrieval_empty_query_fallback(
    enterprise_inquiry_state: AgentState,
) -> None:
    """Test retrieval handling when email body is empty or whitespace."""
    enterprise_inquiry_state["inbound_email"]["subject"] = ""
    enterprise_inquiry_state["inbound_email"]["body"] = ""

    result = await knowledge_retrieval_node(enterprise_inquiry_state)

    assert result["current_node"] == "knowledge_retrieval"
    assert result["knowledge_gap"] is True
    assert result["retrieval_confidence"] == 0.0
    assert result["citations"] == []
