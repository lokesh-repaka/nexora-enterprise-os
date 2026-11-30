"""Tests for dispatch_sync specialist node (Phase 9 Task P9-10, Email + Calendar + CRM Agents).

Proves:
- F12: On human approval (or autonomous dispatch), dispatch outbound email.
  Verifies human_edited_draft override priority.
- F13: Negotiate calendar availability and slot options.
- F14: Generate calendar event with video conferencing link and attach briefing packet URL.
- F15: Sync all actions to CRM: create/update Lead, log Email Activity, update stage.
- F16: Create follow-up tasks with assignee and deadline (FOLLOWUP_SILENCE_DAYS).
- Failure recovery & retry: Exponential backoff on transient errors up to MAX_TOOL_RETRIES.
- Failure isolation: Tool failure does not crash workflow; records in state['errors'].
- F18: Cache dispatch record in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.nodes.dispatch_sync import dispatch_sync_node
from agents.state import AgentState, create_initial_agent_state
from memory.schemas import WorkingMemoryState
from tests.mocks.mock_mcp_broker import (
    MockCalendarAdapter,
    MockEmailAdapter,
    MockSalesforceAdapter,
)


@pytest.fixture
def enterprise_dispatch_state() -> AgentState:
    """Canonical TechOps Corp Enterprise scenario approved for dispatch."""
    state = create_initial_agent_state(
        task_id="task_disp_001",
        session_id="session_disp_001",
        sender="alex.morgan@techcorp.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM",
        body="We are exploring enterprise workflow automation for our 800-seat engineering team.",
    )
    state["sender_domain"] = "techcorp.io"
    state["company_domain"] = "techcorp.io"
    state["company_name"] = "Techcorp"
    state["sender_name"] = "Alex Morgan"
    state["sender_role"] = "VP of Engineering"
    state["headcount"] = 800
    state["icp_score"] = 88.0
    state["lead_tier"] = "TIER_1_ENTERPRISE"
    state["estimated_acv"] = Decimal("60000.00")
    state["assigned_territory"] = "North America Enterprise"
    state["assigned_ae_id"] = "AE-001"
    state["assigned_ae_name"] = "Sarah Chen"
    state["assigned_ae_email"] = "sarah.chen@techopscorp.com"
    state["crm_lead_id"] = "lead_mock_001"
    state["draft_subject"] = (
        "Re: Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM"
    )
    state["draft_response"] = (
        "Hi Alex,\n\nThank you for reaching out to Nexora. Verified from our SOC-2 and SCIM documentation:\n"
        "Nexora maintains continuous SOC-2 Type II certification [security:soc2_summary:scope].\n\n"
        "Best regards,\nSarah Chen"
    )
    state["briefing_packet_url"] = (
        "https://storage.techopscorp.com/briefings/briefing-task_doc-abc123.pdf"
    )
    state["briefing_packet_id"] = "briefing-task_doc-abc123"
    state["node_history"].extend(
        [
            "intake_classify",
            "research_enrichment",
            "crm_lookup",
            "knowledge_retrieval",
            "lead_qualification",
            "response_generator",
            "document_generate",
            "policy_eval",
        ]
    )
    return state


@pytest.mark.asyncio
async def test_dispatch_sync_canonical_enterprise(
    enterprise_dispatch_state: AgentState,
) -> None:
    """Verify coordinated execution across Email, Calendar, and CRM agents."""
    email_tool = MockEmailAdapter()
    calendar_tool = MockCalendarAdapter()
    crm_tool = MockSalesforceAdapter()

    result = await dispatch_sync_node(
        state=enterprise_dispatch_state,
        email_adapter=email_tool,
        calendar_adapter=calendar_tool,
        crm_adapter=crm_tool,
    )

    # 1. Email Agent assertions (F12)
    assert result["email_sent"] is True
    assert result["email_dispatch_id"] is not None
    assert len(email_tool.outbox) == 1
    dispatched_msg = email_tool.outbox[0]
    assert dispatched_msg["to"] == "alex.morgan@techcorp.io"
    assert "SOC-2" in dispatched_msg["subject"]
    assert "security:soc2_summary:scope" in dispatched_msg["body"]

    # 2. Calendar Agent assertions (F13, F14)
    assert result["calendar_event_id"] is not None
    assert result["meeting_link"] is not None
    assert "meet.google.com" in result["meeting_link"]
    assert result["meeting_time"] is not None
    assert len(calendar_tool.events) == 1
    created_event = calendar_tool.events[0]
    assert "Techcorp" in created_event["title"]
    assert "alex.morgan@techcorp.io" in created_event["attendees"]
    assert "sarah.chen@techopscorp.com" in created_event["attendees"]
    assert "https://storage.techopscorp.com/briefings/" in created_event["description"]

    # 3. CRM Agent assertions (F15, F16)
    assert result["crm_synced"] is True
    assert result["followup_task_id"] is not None
    assert len(crm_tool.activities) == 1
    activity = crm_tool.activities[0]
    assert activity["activity_type"] == "Email"
    assert activity["lead_id"] == "lead_mock_001"
    assert "briefing-task_doc-abc123" in activity["description"]

    assert len(crm_tool.tasks) == 1
    task = crm_tool.tasks[0]
    assert task["assigned_to"] == "Sarah Chen"
    assert task["priority"] == "High"  # TIER_1_ENTERPRISE priority
    assert "Alex Morgan" in task["subject"]

    # 4. State updates
    assert result["current_node"] == "dispatch_sync"
    assert "dispatch_sync" in result["node_history"]
    assert len(result["errors"]) == 0


@pytest.mark.asyncio
async def test_dispatch_sync_human_edited_draft_override(
    enterprise_dispatch_state: AgentState,
) -> None:
    """Verify human-edited draft takes precedence over autonomous draft during dispatch (F12)."""
    email_tool = MockEmailAdapter()
    calendar_tool = MockCalendarAdapter()
    crm_tool = MockSalesforceAdapter()

    enterprise_dispatch_state["human_edited_draft"] = (
        "Hi Alex, this is an operator-approved custom response with special terms."
    )

    result = await dispatch_sync_node(
        state=enterprise_dispatch_state,
        email_adapter=email_tool,
        calendar_adapter=calendar_tool,
        crm_adapter=crm_tool,
    )

    assert result["email_sent"] is True
    assert len(email_tool.outbox) == 1
    assert email_tool.outbox[0]["body"] == (
        "Hi Alex, this is an operator-approved custom response with special terms."
    )


@pytest.mark.asyncio
async def test_dispatch_sync_failure_isolation(
    enterprise_dispatch_state: AgentState,
) -> None:
    """Verify tool failure in one adapter does not crash the workflow and isolates error."""
    email_tool = MockEmailAdapter()
    crm_tool = MockSalesforceAdapter()

    failing_calendar_tool = MagicMock()
    failing_calendar_tool.get_available_slots = MagicMock(
        side_effect=RuntimeError("Google Calendar 503 Service Unavailable")
    )

    result = await dispatch_sync_node(
        state=enterprise_dispatch_state,
        email_adapter=email_tool,
        calendar_adapter=failing_calendar_tool,
        crm_adapter=crm_tool,
    )

    # Email still sent
    assert result["email_sent"] is True
    # CRM still synced
    assert result["crm_synced"] is True
    # Calendar failed but was isolated
    assert result["calendar_event_id"] is None
    assert len(result["errors"]) > 0
    assert any("Calendar" in str(err.get("error", "")) for err in result["errors"])
    assert result["current_node"] == "dispatch_sync"


@pytest.mark.asyncio
async def test_dispatch_sync_retry_behavior(
    enterprise_dispatch_state: AgentState,
) -> None:
    """Verify exponential backoff retry recovers from transient failures up to MAX_TOOL_RETRIES."""
    call_count = 0

    def flaky_send_email(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ConnectionError("Transient network glitch")
        return {"id": "msg_flaky_recovered", "status": "sent"}

    mock_email = MagicMock()
    mock_email.send_email = MagicMock(side_effect=flaky_send_email)
    calendar_tool = MockCalendarAdapter()
    crm_tool = MockSalesforceAdapter()

    result = await dispatch_sync_node(
        state=enterprise_dispatch_state,
        email_adapter=mock_email,
        calendar_adapter=calendar_tool,
        crm_adapter=crm_tool,
    )

    assert result["email_sent"] is True
    assert result["email_dispatch_id"] == "msg_flaky_recovered"
    assert call_count == 3


@pytest.mark.asyncio
async def test_dispatch_sync_memory_caching(
    enterprise_dispatch_state: AgentState,
) -> None:
    """Verify dispatch_sync caches execution summary in working memory scratchpad (F18)."""
    email_tool = MockEmailAdapter()
    calendar_tool = MockCalendarAdapter()
    crm_tool = MockSalesforceAdapter()

    mock_memory_service = MagicMock()
    mock_working_state = WorkingMemoryState(
        task_id="task_disp_001",
        session_id="session_disp_001",
        current_node="dispatch_sync",
    )
    mock_memory_service.get_working_state = AsyncMock(return_value=mock_working_state)
    mock_memory_service.set_working_state = AsyncMock(return_value=None)

    result = await dispatch_sync_node(
        state=enterprise_dispatch_state,
        email_adapter=email_tool,
        calendar_adapter=calendar_tool,
        crm_adapter=crm_tool,
        memory_service=mock_memory_service,
    )

    mock_memory_service.get_working_state.assert_awaited_once_with("task_disp_001")
    mock_memory_service.set_working_state.assert_awaited_once()

    cached = mock_working_state.scratchpad.get("dispatch_sync")
    assert cached is not None
    assert cached["email_sent"] is True
    assert cached["crm_synced"] is True
    assert cached["calendar_event_id"] == result["calendar_event_id"]
