"""Tests for followup_schedule specialist node (Phase 9 Task P9-11, Follow-Up Agent).

Proves:
- F16: Schedule follow-up tasks and deadlines based on configurable FOLLOWUP_SILENCE_DAYS.
- F17: Re-engage stale leads after silence window; monitors open opportunities until closure.
- F18: Cache follow-up monitor schedule in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.nodes.followup_schedule import (
    evaluate_stale_lead_reengagement,
    followup_schedule_node,
)
from agents.state import AgentState, create_initial_agent_state
from memory.schemas import WorkingMemoryState


@pytest.fixture
def enterprise_followup_state() -> AgentState:
    """Canonical TechOps Corp Enterprise scenario post-dispatch."""
    state = create_initial_agent_state(
        task_id="task_fol_001",
        session_id="session_fol_001",
        sender="alex.morgan@techcorp.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM",
        body="We are exploring enterprise workflow automation for our 800-seat engineering team.",
    )
    state["sender_domain"] = "techcorp.io"
    state["company_domain"] = "techcorp.io"
    state["company_name"] = "Techcorp"
    state["sender_name"] = "Alex Morgan"
    state["lead_tier"] = "TIER_1_ENTERPRISE"
    state["estimated_acv"] = Decimal("60000.00")
    state["assigned_territory"] = "North America Enterprise"
    state["assigned_ae_name"] = "Sarah Chen"
    state["assigned_ae_email"] = "sarah.chen@techopscorp.com"
    state["crm_lead_id"] = "lead_mock_001"
    state["email_sent"] = True
    state["email_dispatch_id"] = "msg_mock_001"
    state["followup_silence_days"] = 3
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
            "dispatch_sync",
        ]
    )
    return state


@pytest.mark.asyncio
async def test_followup_schedule_canonical_enterprise(
    enterprise_followup_state: AgentState,
) -> None:
    """Verify follow-up schedule calculates due date and queues active cadence (F16)."""
    result = await followup_schedule_node(state=enterprise_followup_state)

    assert result["followup_scheduled"] is True
    assert result["followup_status"] == "ACTIVE_CADENCE"
    assert result["followup_silence_days"] == 3

    # Due date should be exactly 3 days from today
    expected_due = (datetime.now(timezone.utc) + timedelta(days=3)).strftime("%Y-%m-%d")
    assert result["followup_due_date"] == expected_due

    # Node tracking
    assert result["current_node"] == "followup_schedule"
    assert "followup_schedule" in result["node_history"]


@pytest.mark.asyncio
async def test_followup_schedule_skipped_for_spam_and_unqualified() -> None:
    """Verify spam and unqualified leads are excluded from automated follow-up cadences."""
    # Case 1: Spam
    spam_state = create_initial_agent_state(
        task_id="task_spam_001",
        session_id="session_spam_001",
        sender="spammer@phish.net",
        recipient="sales@techopscorp.com",
        subject="Cheap Rolex Watches",
        body="Buy now at huge discounts!",
    )
    spam_state["is_spam"] = True

    spam_result = await followup_schedule_node(state=spam_state)
    assert spam_result["followup_scheduled"] is False
    assert spam_result["followup_status"] == "SKIPPED_SPAM"
    assert spam_result["followup_due_date"] is None

    # Case 2: Unqualified
    unqual_state = create_initial_agent_state(
        task_id="task_unqual_001",
        session_id="session_unqual_001",
        sender="student@school.edu",
        recipient="sales@techopscorp.com",
        subject="Project research question",
        body="I am writing a school paper on AI.",
    )
    unqual_state["lead_tier"] = "UNQUALIFIED"

    unqual_result = await followup_schedule_node(state=unqual_state)
    assert unqual_result["followup_scheduled"] is False
    assert unqual_result["followup_status"] == "SKIPPED_UNQUALIFIED"
    assert unqual_result["followup_due_date"] is None


@pytest.mark.asyncio
async def test_followup_schedule_pre_meeting_monitoring(
    enterprise_followup_state: AgentState,
) -> None:
    """Verify follow-up monitors meeting confirmation when calendar event is booked."""
    enterprise_followup_state["calendar_event_id"] = "event_mock_12345"
    enterprise_followup_state["meeting_time"] = "2026-12-05T15:00:00Z"

    result = await followup_schedule_node(state=enterprise_followup_state)

    assert result["followup_scheduled"] is True
    assert result["followup_status"] == "SCHEDULED_PRE_MEETING"
    assert result["followup_due_date"] is not None


def test_stale_lead_reengagement_cadence() -> None:
    """Verify stale lead re-engagement evaluation logic across silence windows and stages (F17)."""
    # 1. Active within window (< 3 days)
    res_active = evaluate_stale_lead_reengagement(
        days_silent=2, silence_threshold_days=3, lead_status="Working - Contacted"
    )
    assert res_active["should_reengage"] is False
    assert res_active["action"] == "AWAITING_SILENCE_WINDOW"

    # 2. Reached threshold (3 days, 1 prior outreach) -> Step 2 Check-in
    res_step2 = evaluate_stale_lead_reengagement(
        days_silent=3,
        silence_threshold_days=3,
        lead_status="Working - Contacted",
        prior_outreach_count=1,
    )
    assert res_step2["should_reengage"] is True
    assert res_step2["action"] == "DISPATCH_CHECKIN_1"
    assert res_step2["cadence_step"] == 2

    # 3. Extended silence (prior outreach = 2) -> Step 3 Collateral
    res_step3 = evaluate_stale_lead_reengagement(
        days_silent=4,
        silence_threshold_days=3,
        lead_status="Working - Contacted",
        prior_outreach_count=2,
    )
    assert res_step3["should_reengage"] is True
    assert res_step3["action"] == "DISPATCH_CHECKIN_2"
    assert res_step3["cadence_step"] == 3

    # 4. Multi-touch silence (prior outreach >= 3) -> Escalate to AE
    res_escalate = evaluate_stale_lead_reengagement(
        days_silent=5,
        silence_threshold_days=3,
        lead_status="Working - Contacted",
        prior_outreach_count=3,
    )
    assert res_escalate["should_reengage"] is True
    assert res_escalate["action"] == "ESCALATE_AE_OUTREACH"

    # 5. Terminal stage -> No-op
    res_terminal = evaluate_stale_lead_reengagement(
        days_silent=10, silence_threshold_days=3, lead_status="Closed - Converted"
    )
    assert res_terminal["should_reengage"] is False
    assert res_terminal["action"] == "TERMINAL_NOOP"


@pytest.mark.asyncio
async def test_followup_schedule_memory_caching(
    enterprise_followup_state: AgentState,
) -> None:
    """Verify followup_schedule caches monitoring metadata in working memory scratchpad (F18)."""
    mock_memory_service = MagicMock()
    mock_working_state = WorkingMemoryState(
        task_id="task_fol_001",
        session_id="session_fol_001",
        current_node="followup_schedule",
    )
    mock_memory_service.get_working_state = AsyncMock(return_value=mock_working_state)
    mock_memory_service.set_working_state = AsyncMock(return_value=None)

    result = await followup_schedule_node(
        state=enterprise_followup_state,
        memory_service=mock_memory_service,
    )

    mock_memory_service.get_working_state.assert_awaited_once_with("task_fol_001")
    mock_memory_service.set_working_state.assert_awaited_once()

    cached = mock_working_state.scratchpad.get("followup_schedule")
    assert cached is not None
    assert cached["followup_scheduled"] is True
    assert cached["followup_status"] == result["followup_status"]
    assert cached["followup_due_date"] == result["followup_due_date"]
