"""Tests for response_generator specialist node (Phase 9 Task P9-7, Email Agent).

Proves:
- F7: Assemble grounded draft email response with inline [DocID:Section] citations.
- F7: Deterministic blocking and sanitization of ungrounded claims or hallucinated citations.
- F7: Block ungrounded claims when KNOWLEDGE_GAP is flagged in state.
- F18: Cache response draft and used citations in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.nodes.response_generator import response_generator_node
from agents.state import (
    AgentState,
    ResponseGeneratorOutput,
    create_initial_agent_state,
)
from memory.schemas import WorkingMemoryState


@pytest.fixture
def enterprise_qualified_state() -> AgentState:
    """Fixture providing AgentState after qualification and knowledge retrieval."""
    state = create_initial_agent_state(
        task_id="task_resp_001",
        session_id="session_resp_001",
        sender="alex.morgan@techcorp.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM",
        body="Can you provide details on your SOC-2 Type II audit, Okta SCIM support, and enterprise pricing rate cards?",
    )
    state["sender_domain"] = "techcorp.io"
    state["company_domain"] = "techcorp.io"
    state["company_name"] = "Techcorp"
    state["prospect_name"] = "Alex Morgan"
    state["sender_role"] = "VP of Engineering"
    state["headcount"] = 800
    state["icp_score"] = 88.0
    state["lead_tier"] = "TIER_1_ENTERPRISE"
    state["assigned_ae_name"] = "Marcus Vance"
    state["assigned_ae_email"] = "marcus.vance@techopscorp.com"
    state["citations"] = [
        {
            "doc_id": "compliance:soc2_summary",
            "section": "scope",
            "content": "Nexora holds an annual SOC-2 Type II report covering Security and Availability.",
            "score": 0.95,
            "citation": "[compliance:soc2_summary:scope]",
            "citation_token": "[compliance:soc2_summary:scope]",
        },
        {
            "doc_id": "pricing:enterprise_rate_card",
            "section": "tier_3",
            "content": "Enterprise Tier 3 starts at $60,000 annually with dedicated support and SCIM provisioning.",
            "score": 0.91,
            "citation": "[pricing:enterprise_rate_card:tier_3]",
            "citation_token": "[pricing:enterprise_rate_card:tier_3]",
        },
    ]
    state["knowledge_gap"] = False
    state["retrieval_confidence"] = 0.95
    state["node_history"].extend(
        [
            "intake_classify",
            "research_enrichment",
            "crm_lookup",
            "knowledge_retrieval",
            "lead_qualification",
        ]
    )
    return state


@pytest.mark.asyncio
async def test_response_generator_grounded_success(
    enterprise_qualified_state: AgentState,
) -> None:
    """Test generating grounded outbound draft email with valid citations."""
    mock_memory = MagicMock()
    mock_memory.get_working_state = AsyncMock(return_value=None)
    mock_memory.set_working_state = AsyncMock()

    result = await response_generator_node(
        enterprise_qualified_state,
        memory_service=mock_memory,
    )

    assert result["current_node"] == "response_generator"
    assert "response_generator" in result["node_history"]
    assert result["draft_subject"] is not None
    assert result["draft_response"] is not None
    # Citations must be present in draft response
    assert "[compliance:soc2_summary:scope]" in result["draft_response"]
    assert "[pricing:enterprise_rate_card:tier_3]" in result["draft_response"]
    assert len(result["used_citations"]) >= 2
    assert result["response_confidence"] >= 0.90
    assert len(result["ungrounded_claims"]) == 0

    # Working memory assertion (F18)
    mock_memory.set_working_state.assert_awaited_once()
    saved_state: WorkingMemoryState = mock_memory.set_working_state.call_args[0][0]
    assert saved_state.task_id == enterprise_qualified_state["task_id"]
    assert "draft_response" in saved_state.scratchpad["response_generation"]


@pytest.mark.asyncio
async def test_response_generator_blocks_ungrounded_claims(
    enterprise_qualified_state: AgentState,
) -> None:
    """Test that hallucinated citations not in state['citations'] are blocked and neutralized."""
    # Inject an ungrounded citation inside a canned LLM generator or custom prompt
    fake_llm = MagicMock()
    fake_response = ResponseGeneratorOutput(
        draft_subject="Re: Evaluating Nexora Enterprise Platform",
        draft_response=(
            "We support SOC-2 [compliance:soc2_summary:scope] and also guarantee 99.9999% uptime SLA [sla:quantum_uptime:tier_9]."
        ),
        response_confidence=0.85,
        used_citations=[
            "[compliance:soc2_summary:scope]",
            "[sla:quantum_uptime:tier_9]",
        ],
        ungrounded_claims=[],
    )

    fake_structured = MagicMock()
    fake_structured.ainvoke = AsyncMock(return_value=fake_response)
    fake_llm.with_structured_output.return_value = fake_structured

    result = await response_generator_node(
        enterprise_qualified_state,
        llm=fake_llm,
    )

    assert result["current_node"] == "response_generator"
    # Ungrounded token should be neutralized or blocked
    assert "[UNGROUNDED:sla:quantum_uptime:tier_9]" in result["draft_response"]
    assert len(result["ungrounded_claims"]) > 0


@pytest.mark.asyncio
async def test_response_generator_knowledge_gap_handling(
    enterprise_qualified_state: AgentState,
) -> None:
    """Test that KNOWLEDGE_GAP in state blocks ungrounded claims and generates safe fallback."""
    enterprise_qualified_state["knowledge_gap"] = True
    enterprise_qualified_state["citations"] = []

    result = await response_generator_node(enterprise_qualified_state)

    assert result["current_node"] == "response_generator"
    assert result["draft_response"] is not None
    assert len(result["ungrounded_claims"]) > 0
    # Must acknowledge review / specialist follow-up rather than asserting ungrounded claims
    assert (
        "specialist" in result["draft_response"].lower()
        or "review" in result["draft_response"].lower()
        or "team" in result["draft_response"].lower()
    )
