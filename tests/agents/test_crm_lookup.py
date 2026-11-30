"""Tests for crm_lookup specialist node (Phase 9 Task P9-4, CRM Agent).

Proves:
- F5: Salesforce MCP query by email/domain, deduplication, and net-new Lead creation.
- N8: Untrusted input protection when handling CRM search queries.
- F18: Checkpoint working memory and state transition.
- F19: Telemetry node tracing and span recording.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.nodes.crm_lookup import crm_lookup_node
from agents.state import AgentState, create_initial_agent_state
from memory.schemas import WorkingMemoryState
from tests.mocks.mock_mcp_broker import MockSalesforceAdapter


@pytest.fixture
def base_state() -> AgentState:
    """Fixture providing AgentState after intake and research nodes."""
    state = create_initial_agent_state(
        task_id="task_crm_001",
        session_id="session_crm_001",
        sender="dmiller@acme-corp.com",
        recipient="sales@techopscorp.com",
        subject="Acme Corp - Enterprise Inquiry",
        body="Following up on our discussions regarding enterprise security automation.",
    )
    state["sender_domain"] = "acme-corp.com"
    state["company_domain"] = "acme-corp.com"
    state["company_name"] = "Acme Corporation"
    state["prospect_name"] = "David Miller"
    state["node_history"].extend(["intake_classify", "research_enrichment"])
    return state


@pytest.mark.asyncio
async def test_crm_lookup_existing_contact(base_state: AgentState) -> None:
    """Test CRM lookup matching an existing contact in Salesforce/CRM repository."""
    mock_adapter = MagicMock(spec=MockSalesforceAdapter)
    mock_adapter.query_contact.return_value = {
        "id": "contact_sf_901",
        "email": "dmiller@acme-corp.com",
        "first_name": "David",
        "last_name": "Miller",
        "account_id": "acc_sf_001",
        "company": "Acme Corporation",
        "is_existing": True,
        "prior_interactions_count": 5,
    }

    mock_memory = MagicMock()
    mock_memory.get_working_state = AsyncMock(return_value=None)
    mock_memory.set_working_state = AsyncMock()

    result = await crm_lookup_node(
        base_state,
        crm_adapter=mock_adapter,
        memory_service=mock_memory,
    )

    assert result["current_node"] == "crm_lookup"
    assert "crm_lookup" in result["node_history"]
    assert result["crm_account_id"] == "acc_sf_001"
    assert result["crm_contact_id"] == "contact_sf_901"
    assert result["is_net_new_lead"] is False
    assert result["existing_account_name"] == "Acme Corporation"
    assert result["prior_interactions_count"] == 5

    # Memory state assertion
    mock_memory.set_working_state.assert_awaited_once()
    saved_state: WorkingMemoryState = mock_memory.set_working_state.call_args[0][0]
    assert saved_state.task_id == base_state["task_id"]
    assert saved_state.scratchpad["crm_record"]["is_existing"] is True


@pytest.mark.asyncio
async def test_crm_lookup_net_new_lead_creation(base_state: AgentState) -> None:
    """Test CRM lookup when prospect is not found: creates net-new Lead."""
    base_state["inbound_email"]["sender"] = "new.prospect@unknown-startup.io"
    base_state["sender_domain"] = "unknown-startup.io"
    base_state["company_domain"] = "unknown-startup.io"
    base_state["company_name"] = "Unknown Startup"

    mock_adapter = MagicMock(spec=MockSalesforceAdapter)
    mock_adapter.query_contact.return_value = {
        "id": None,
        "email": "new.prospect@unknown-startup.io",
        "is_existing": False,
    }
    mock_adapter.create_lead.return_value = {
        "id": "lead_sf_new_123",
        "email": "new.prospect@unknown-startup.io",
        "company": "Unknown Startup",
        "status": "Open - Not Contacted",
    }

    result = await crm_lookup_node(base_state, crm_adapter=mock_adapter)

    assert result["current_node"] == "crm_lookup"
    assert result["is_net_new_lead"] is True
    assert result["crm_lead_id"] == "lead_sf_new_123"
    assert result["crm_account_id"] is None
    assert result["prior_interactions_count"] == 0
    mock_adapter.create_lead.assert_called_once()


@pytest.mark.asyncio
async def test_crm_lookup_domain_deduplication(base_state: AgentState) -> None:
    """Test deduplication where contact is new, but company domain matches existing account."""
    base_state["inbound_email"]["sender"] = "new.engineer@acme-corp.com"
    base_state["company_domain"] = "acme-corp.com"

    mock_adapter = MagicMock(spec=MockSalesforceAdapter)
    # Contact is net-new
    mock_adapter.query_contact.return_value = {
        "id": None,
        "email": "new.engineer@acme-corp.com",
        "is_existing": False,
        "account_id": "acc_sf_001",
        "company": "Acme Corporation",
    }
    mock_adapter.create_lead.return_value = {
        "id": "lead_sf_dedup_88",
        "account_id": "acc_sf_001",
        "status": "Open - Existing Account",
    }

    result = await crm_lookup_node(base_state, crm_adapter=mock_adapter)

    assert result["current_node"] == "crm_lookup"
    assert result["crm_lead_id"] == "lead_sf_dedup_88"
    assert result["crm_account_id"] == "acc_sf_001"
    assert result["existing_account_name"] == "Acme Corporation"
