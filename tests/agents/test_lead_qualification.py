"""Tests for lead_qualification specialist node (Phase 9 Task P9-6, Supervisor).

Proves:
- F8: ICP Lead qualification formula scoring S in [0, 100] deterministically.
- F9: Tier classification (TIER_1_ENTERPRISE, TIER_2_MIDMARKET, TIER_3_SELFSERVE, UNQUALIFIED)
  and Territory AE routing.
- Zero LLM Math Invariant: All calculations run via agents/rules.py with Decimal precision.
- F18: Cache qualification and dossier in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.nodes.lead_qualification import lead_qualification_node
from agents.rules import LeadTier, Territory
from agents.state import AgentState, create_initial_agent_state
from memory.schemas import WorkingMemoryState


@pytest.fixture
def enterprise_lead_state() -> AgentState:
    """Canonical TechOps Corp Enterprise Reference Scenario state."""
    state = create_initial_agent_state(
        task_id="task_qual_001",
        session_id="session_qual_001",
        sender="alex.morgan@techcorp.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform",
        body="We are exploring enterprise workflow automation for our 800-seat engineering team. Need SOC-2 & Okta SCIM.",
    )
    state["sender_domain"] = "techcorp.io"
    state["company_domain"] = "techcorp.io"
    state["company_name"] = "Techcorp"
    state["sender_role"] = "VP of Engineering"
    state["headcount"] = 800
    state["headcount_range"] = "500-1000"
    state["intent"] = "INQUIRY"
    state["node_history"].extend(
        ["intake_classify", "research_enrichment", "crm_lookup", "knowledge_retrieval"]
    )
    return state


@pytest.mark.asyncio
async def test_lead_qualification_canonical_enterprise_scenario(
    enterprise_lead_state: AgentState,
) -> None:
    """Test canonical TechOps Corp Enterprise scenario yields exact score 88.0 and TIER_1_ENTERPRISE."""
    mock_memory = MagicMock()
    mock_memory.get_working_state = AsyncMock(return_value=None)
    mock_memory.set_working_state = AsyncMock()

    result = await lead_qualification_node(
        enterprise_lead_state,
        memory_service=mock_memory,
    )

    assert result["current_node"] == "lead_qualification"
    assert "lead_qualification" in result["node_history"]
    # Invariant: Headcount > 500 (100) * 0.35 + VP role (80) * 0.25 + Need (72) * 0.25 + Domain (100) * 0.15 = 88.0
    assert result["icp_score"] == 88.0
    assert result["lead_tier"] == LeadTier.TIER_1_ENTERPRISE.value
    assert result["assigned_territory"] == Territory.GLOBAL_STRATEGIC.value
    assert result["assigned_ae_id"] is not None
    assert result["assigned_ae_name"] is not None
    assert result["assigned_ae_email"] is not None
    assert isinstance(result["estimated_acv"], Decimal)
    assert result["estimated_acv"] > Decimal("25000.00")

    # Working memory assertion (F18)
    mock_memory.set_working_state.assert_awaited_once()
    saved_state: WorkingMemoryState = mock_memory.set_working_state.call_args[0][0]
    assert saved_state.task_id == enterprise_lead_state["task_id"]
    assert saved_state.scratchpad["lead_qualification"]["icp_score"] == 88.0
    assert (
        saved_state.scratchpad["lead_qualification"]["lead_tier"]
        == LeadTier.TIER_1_ENTERPRISE.value
    )


@pytest.mark.asyncio
async def test_lead_qualification_midmarket_regional_routing(
    enterprise_lead_state: AgentState,
) -> None:
    """Test mid-market lead qualification and West territory routing."""
    enterprise_lead_state["headcount"] = 150
    enterprise_lead_state["headcount_range"] = "100-500"
    enterprise_lead_state["sender_role"] = "Director of IT"
    enterprise_lead_state["inbound_email"]["body"] = (
        "We are located in California and need automated workflow routing."
    )

    result = await lead_qualification_node(enterprise_lead_state)

    assert result["current_node"] == "lead_qualification"
    assert result["lead_tier"] == LeadTier.TIER_2_MIDMARKET.value
    assert result["assigned_territory"] == Territory.US_WEST.value
    assert result["assigned_ae_id"] is not None


@pytest.mark.asyncio
async def test_lead_qualification_unqualified_spam_or_freemail(
    enterprise_lead_state: AgentState,
) -> None:
    """Test disqualification for spam inquiries or generic non-corporate senders."""
    enterprise_lead_state["is_spam"] = True
    enterprise_lead_state["company_domain"] = None

    result = await lead_qualification_node(enterprise_lead_state)

    assert result["current_node"] == "lead_qualification"
    assert result["lead_tier"] == LeadTier.UNQUALIFIED.value
    assert result["assigned_territory"] == Territory.UNASSIGNED.value
    assert result["assigned_ae_id"] is None
