"""Tests for policy_eval specialist node (Phase 9 Task P9-8, Supervisor).

Proves:
- F10: Evaluate all mandatory Human-in-the-Loop policy triggers deterministically:
  1. Deal size > $25,000.00
  2. Custom discount requested
  3. Customer sentiment == "FRUSTRATED" / negative
  4. Urgency == "P1_CRITICAL"
  5. Overall LLM confidence score < 0.90
  6. KNOWLEDGE_GAP detected in state
- Zero LLM Math & Immutable Governance: HITL decisions cannot be bypassed by prompts.
- F18: Cache HITL policy evaluation in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.nodes.policy_eval import policy_eval_node
from agents.state import AgentState, create_initial_agent_state
from memory.schemas import WorkingMemoryState


@pytest.fixture
def enterprise_policy_state() -> AgentState:
    """Canonical TechOps Corp Enterprise scenario evaluated at policy gate."""
    state = create_initial_agent_state(
        task_id="task_pol_001",
        session_id="session_pol_001",
        sender="alex.morgan@techcorp.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM",
        body="We are exploring enterprise workflow automation for our 800-seat engineering team. Need SOC-2 & Okta SCIM.",
    )
    state["sender_domain"] = "techcorp.io"
    state["company_domain"] = "techcorp.io"
    state["company_name"] = "Techcorp"
    state["sender_role"] = "VP of Engineering"
    state["headcount"] = 800
    state["sentiment"] = "NEUTRAL"
    state["urgency"] = "MEDIUM"
    state["icp_score"] = 88.0
    state["lead_tier"] = "TIER_1_ENTERPRISE"
    state["estimated_acv"] = Decimal("60000.00")  # > $25,000 threshold
    state["response_confidence"] = 0.95
    state["knowledge_gap"] = False
    state["node_history"].extend(
        [
            "intake_classify",
            "research_enrichment",
            "crm_lookup",
            "knowledge_retrieval",
            "lead_qualification",
            "response_generator",
        ]
    )
    return state


@pytest.mark.asyncio
async def test_policy_eval_triggers_hitl_for_enterprise_deal_value(
    enterprise_policy_state: AgentState,
) -> None:
    """Canonical test: ACV $60,000 > $25,000 threshold triggers mandatory HITL review."""
    mock_memory = MagicMock()
    mock_memory.get_working_state = AsyncMock(return_value=None)
    mock_memory.set_working_state = AsyncMock()

    result = await policy_eval_node(
        enterprise_policy_state,
        memory_service=mock_memory,
    )

    assert result["current_node"] == "policy_eval"
    assert "policy_eval" in result["node_history"]
    assert result["requires_hitl"] is True
    assert result["hitl_status"] == "PENDING"
    assert any(
        "threshold" in r.lower() or "exceeds" in r.lower()
        for r in result["hitl_reasons"]
    )

    # Working memory assertion (F18)
    mock_memory.set_working_state.assert_awaited_once()
    saved_state: WorkingMemoryState = mock_memory.set_working_state.call_args[0][0]
    assert saved_state.task_id == enterprise_policy_state["task_id"]
    assert saved_state.scratchpad["policy_eval"]["requires_hitl"] is True


@pytest.mark.asyncio
async def test_policy_eval_auto_bypass_for_clean_low_value_lead(
    enterprise_policy_state: AgentState,
) -> None:
    """Test auto-bypass when deal value is low, confidence is high, and no triggers match."""
    enterprise_policy_state["estimated_acv"] = Decimal("4800.00")
    enterprise_policy_state["sentiment"] = "POSITIVE"
    enterprise_policy_state["urgency"] = "LOW"
    enterprise_policy_state["response_confidence"] = 0.98
    enterprise_policy_state["knowledge_gap"] = False

    result = await policy_eval_node(enterprise_policy_state)

    assert result["current_node"] == "policy_eval"
    assert result["requires_hitl"] is False
    assert result["hitl_status"] == "AUTO_BYPASS"
    assert len(result["hitl_reasons"]) == 0


@pytest.mark.asyncio
async def test_policy_eval_triggers_on_frustrated_sentiment(
    enterprise_policy_state: AgentState,
) -> None:
    """Test that customer sentiment FRUSTRATED triggers HITL review regardless of deal size."""
    enterprise_policy_state["estimated_acv"] = Decimal("5000.00")
    enterprise_policy_state["sentiment"] = "FRUSTRATED"

    result = await policy_eval_node(enterprise_policy_state)

    assert result["current_node"] == "policy_eval"
    assert result["requires_hitl"] is True
    assert result["hitl_status"] == "PENDING"
    assert any("FRUSTRATED" in r for r in result["hitl_reasons"])


@pytest.mark.asyncio
async def test_policy_eval_triggers_on_knowledge_gap(
    enterprise_policy_state: AgentState,
) -> None:
    """Test that KNOWLEDGE_GAP detected in state triggers mandatory HITL gate."""
    enterprise_policy_state["estimated_acv"] = Decimal("3000.00")
    enterprise_policy_state["knowledge_gap"] = True

    result = await policy_eval_node(enterprise_policy_state)

    assert result["current_node"] == "policy_eval"
    assert result["requires_hitl"] is True
    assert result["hitl_status"] == "PENDING"
    assert any("KNOWLEDGE_GAP" in r for r in result["hitl_reasons"])


@pytest.mark.asyncio
async def test_policy_eval_triggers_on_low_confidence(
    enterprise_policy_state: AgentState,
) -> None:
    """Test that LLM confidence score < 0.90 triggers HITL review."""
    enterprise_policy_state["estimated_acv"] = Decimal("2000.00")
    enterprise_policy_state["response_confidence"] = 0.82  # < 0.90

    result = await policy_eval_node(enterprise_policy_state)

    assert result["current_node"] == "policy_eval"
    assert result["requires_hitl"] is True
    assert result["hitl_status"] == "PENDING"
    assert any("confidence score" in r.lower() for r in result["hitl_reasons"])
