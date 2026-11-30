"""Tests for audit_close specialist node (Phase 9 Task P9-12, Business Operations Supervisor).

Proves:
- F18: Write episodic memory record containing inquiry summary, actions taken,
  human edits applied, and outcome to PostgreSQL/in-memory store.
- F18: Update rolling long-term account dossier with relationship history and tech stack.
- F19: Emit final WORKFLOW_COMPLETE audit log event and record immutable audit trace.
- Sets workflow_status to COMPLETED (or ARCHIVED_SPAM / FAILED) and sets completed_at timestamp.
- F19: Telemetry node tracing and span recording.
"""

import uuid
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.nodes.audit_close import audit_close_node
from agents.state import AgentState, create_initial_agent_state
from backend.app.core.observability import WorkflowEventType, tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService


@pytest.fixture
def enterprise_audit_state() -> AgentState:
    """Canonical TechOps Corp Enterprise scenario reaching workflow close."""
    ws_uuid = str(uuid.uuid4())
    state = create_initial_agent_state(
        task_id="task_aud_001",
        session_id="session_aud_001",
        sender="alex.morgan@techcorp.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM",
        body="We are exploring enterprise workflow automation for our 800-seat engineering team.",
        workflow_session_id=ws_uuid,
    )
    state["sender_domain"] = "techcorp.io"
    state["company_domain"] = "techcorp.io"
    state["company_name"] = "Techcorp"
    state["sender_name"] = "Alex Morgan"
    state["sender_role"] = "VP of Engineering"
    state["industry"] = "Enterprise Cloud Observability"
    state["headcount"] = 800
    state["tech_stack"] = ["AWS", "Kubernetes", "Terraform", "Okta"]
    state["research_summary"] = "Leading enterprise cloud infrastructure team."
    state["crm_lead_id"] = "lead_mock_001"
    state["crm_account_id"] = "acc_mock_800"
    state["lead_tier"] = "TIER_1_ENTERPRISE"
    state["estimated_acv"] = Decimal("60000.00")
    state["assigned_territory"] = "North America Enterprise"
    state["assigned_ae_id"] = "AE-001"
    state["assigned_ae_name"] = "Sarah Chen"
    state["assigned_ae_email"] = "sarah.chen@techopscorp.com"
    state["used_citations"] = [
        "[compliance:soc2_summary:scope]",
        "[identity:scim_okta:provisioning]",
    ]
    state["email_sent"] = True
    state["email_dispatch_id"] = "msg_dispatched_001"
    state["calendar_event_id"] = "event_mock_001"
    state["meeting_time"] = "2026-12-05T15:00:00Z"
    state["meeting_link"] = "https://meet.google.com/mock-meet"
    state["followup_scheduled"] = True
    state["followup_due_date"] = "2026-12-08"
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
            "followup_schedule",
        ]
    )
    return state


@pytest.mark.asyncio
async def test_audit_close_canonical_enterprise(
    enterprise_audit_state: AgentState,
) -> None:
    """Verify audit_close commits episodic record, updates long-term dossier, and emits completion event."""
    mem_service = MemoryService()

    result = await audit_close_node(
        state=enterprise_audit_state,
        memory_service=mem_service,
    )

    # 1. Status and timestamp checks
    assert result["workflow_status"] == "COMPLETED"
    assert result["completed_at"] is not None
    assert result["episodic_record_id"] is not None
    assert result["account_dossier_updated"] is True
    assert result["audit_log_id"] is not None

    # Node tracking
    assert result["current_node"] == "audit_close"
    assert "audit_close" in result["node_history"]

    # 2. Episodic memory verification (F18)
    episodes = await mem_service.episodic.get_episodes_by_account("techcorp.io")
    assert len(episodes) == 1
    episode = episodes[0]
    assert episode.id == result["episodic_record_id"]
    assert episode.outcome == "COMPLETED"
    action_names = [a.get("action") for a in episode.actions_taken]
    assert "EMAIL_DISPATCHED" in action_names
    assert "CALENDAR_BOOKED" in action_names
    assert "FOLLOWUP_SCHEDULED" in action_names
    assert "[compliance:soc2_summary:scope]" in episode.citations_used

    # 3. Long-term memory verification (F18)
    dossier = await mem_service.get_account_dossier("techcorp.io")
    assert dossier is not None
    assert dossier.company_name == "Techcorp"
    assert dossier.tier == "TIER_1_ENTERPRISE"
    assert dossier.industry == "Enterprise Cloud Observability"
    assert "AWS" in dossier.preferred_tech_stack
    assert "Okta" in dossier.preferred_tech_stack
    assert len(dossier.rolling_notes) >= 1
    assert "COMPLETED" in dossier.rolling_notes[-1]


@pytest.mark.asyncio
async def test_audit_close_spam_archival() -> None:
    """Verify spam inquiry closes with ARCHIVED_SPAM status and does not update account dossier."""
    mem_service = MemoryService()
    spam_state = create_initial_agent_state(
        task_id="task_spam_close_001",
        session_id="session_spam_close_001",
        sender="bot@spamsite.xyz",
        recipient="sales@techopscorp.com",
        subject="Miracle crypto offer",
        body="Get rich overnight with crypto!",
    )
    spam_state["is_spam"] = True
    spam_state["sender_domain"] = "spamsite.xyz"

    result = await audit_close_node(
        state=spam_state,
        memory_service=mem_service,
    )

    assert result["workflow_status"] == "ARCHIVED_SPAM"
    assert result["account_dossier_updated"] is False
    assert result["episodic_record_id"] is not None

    # Episodic log was still created for auditability
    episodes = await mem_service.episodic.get_episodes_by_account("spamsite.xyz")
    assert len(episodes) == 1
    assert episodes[0].outcome == "ARCHIVED_SPAM"
    action_names = [a.get("action") for a in episodes[0].actions_taken]
    assert "ARCHIVED_SPAM" in action_names

    # But long term dossier was NOT created
    dossier = await mem_service.get_account_dossier("spamsite.xyz")
    assert dossier is None


@pytest.mark.asyncio
async def test_audit_close_with_audit_repository(
    enterprise_audit_state: AgentState,
) -> None:
    """Verify audit_close calls ExecutionAuditLogRepository.append when repository is provided."""
    mem_service = MemoryService()
    mock_audit_repo = MagicMock()
    mock_audit_repo.append = AsyncMock(return_value=None)

    result = await audit_close_node(
        state=enterprise_audit_state,
        memory_service=mem_service,
        audit_repo=mock_audit_repo,
    )

    assert result["workflow_status"] == "COMPLETED"
    mock_audit_repo.append.assert_awaited_once()
    call_kwargs = mock_audit_repo.append.await_args.kwargs
    assert call_kwargs["task_id"] == "task_aud_001"
    assert call_kwargs["node_name"] == "audit_close"
    assert call_kwargs["agent_name"] == "Supervisor"
    assert call_kwargs["output_payload"]["workflow_status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_audit_close_workflow_complete_telemetry(
    enterprise_audit_state: AgentState,
) -> None:
    """Verify WORKFLOW_COMPLETE event is dispatched via tracer.event_writer (F19)."""
    mem_service = MemoryService()

    result = await audit_close_node(
        state=enterprise_audit_state,
        memory_service=mem_service,
    )

    events = await tracer.event_writer.get_events("task_aud_001")
    complete_events = [
        e for e in events if e.event_type == WorkflowEventType.WORKFLOW_COMPLETE
    ]
    assert len(complete_events) >= 1
    last_event = complete_events[-1]
    assert last_event.node == "audit_close"
    assert last_event.agent == "Supervisor"
    assert last_event.payload["workflow_status"] == "COMPLETED"
    assert last_event.payload["episodic_record_id"] == result["episodic_record_id"]


@pytest.mark.asyncio
async def test_audit_close_working_memory_caching(
    enterprise_audit_state: AgentState,
) -> None:
    """Verify audit_close caches final disposition in working memory scratchpad (F18)."""
    mem_service = MemoryService()
    working_state = WorkingMemoryState(
        task_id="task_aud_001",
        session_id="session_aud_001",
        current_node="audit_close",
    )
    await mem_service.set_working_state(working_state)

    result = await audit_close_node(
        state=enterprise_audit_state,
        memory_service=mem_service,
    )

    updated_working = await mem_service.get_working_state("task_aud_001")
    assert updated_working is not None
    cached = updated_working.scratchpad.get("audit_close")
    assert cached is not None
    assert cached["workflow_status"] == "COMPLETED"
    assert cached["episodic_record_id"] == result["episodic_record_id"]
    assert cached["audit_log_id"] == result["audit_log_id"]
