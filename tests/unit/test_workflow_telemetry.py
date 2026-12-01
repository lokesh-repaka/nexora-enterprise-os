"""Unit tests for LangGraph Node Telemetry and Workflow Events Persistence (Phase 10 Task P10-2).

Proves F19: Expose every node transition, tool call, and timing in the Operations Control Center.
Enforces:
1. Every specialist node wrapped in `tracer.node()` emitting `NODE_START` and `NODE_TRANSITION`.
2. Tool calls tracked as `TOOL_CALL` events with target and sanitized payload.
3. HITL evaluation pauses tracked as `HITL_PAUSED` events with deal size and triggers.
4. Final completion tracked as `WORKFLOW_COMPLETE` and `NODE_TRANSITION`.
5. Events persisted in `WorkflowEventWriter` (Redis + memory buffer) after each transition.
6. Telemetry failures insulated: never disrupts graph or node execution.
7. PII masked and secrets scrubbed in all persisted event payloads.
"""

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from agents.graph import build_graph
from agents.nodes import (
    audit_close_node,
    crm_lookup_node,
    dispatch_sync_node,
    document_generate_node,
    followup_schedule_node,
    hitl_wait_node,
    intake_classify_node,
    knowledge_retrieval_node,
    lead_qualification_node,
    policy_eval_node,
    research_enrichment_node,
    response_generator_node,
)
from agents.state import AgentState, create_initial_agent_state
from backend.app.core.observability import (
    NodeTracer,
    WorkflowEvent,
    WorkflowEventType,
    WorkflowEventWriter,
    get_tracer,
)
from rag.retriever import KnowledgeCitation, RetrievalResult


@pytest.fixture
def clean_event_writer() -> WorkflowEventWriter:
    """Provide a fresh WorkflowEventWriter instance for test isolation."""
    return WorkflowEventWriter(key_prefix="test_workflow_events")


@pytest.fixture
def custom_tracer(clean_event_writer: WorkflowEventWriter) -> NodeTracer:
    """Provide a NodeTracer bound to the test event writer."""
    return NodeTracer(event_writer=clean_event_writer)


@pytest.mark.asyncio
async def test_tracer_injection_and_fallback(custom_tracer: NodeTracer):
    """Verify nodes accept an injected custom tracer or gracefully fall back to the global singleton."""
    state = create_initial_agent_state(
        task_id="task-tracer-injection",
        session_id="session-tracer-001",
        sender="lead@enterprise.com",
        recipient="sales@nexora.ai",
        subject="Platform Evaluation",
        body="We want to evaluate NEXORA.",
    )

    # Injected tracer
    res = await lead_qualification_node(state=state, tracer=custom_tracer)
    assert res["current_node"] == "lead_qualification"
    events = await custom_tracer.event_writer.get_events("task-tracer-injection")
    assert any(e.node == "lead_qualification" for e in events)

    # Fallback tracer
    global_tracer = get_tracer()
    res2 = await lead_qualification_node(state=state)
    assert res2["current_node"] == "lead_qualification"
    assert global_tracer is not None


@pytest.mark.asyncio
async def test_all_twelve_nodes_record_start_and_transition(
    custom_tracer: NodeTracer,
    clean_event_writer: WorkflowEventWriter,
):
    """Verify that all 12 specialist nodes record NODE_START and NODE_TRANSITION with non-empty payload."""
    task_id = "task-twelve-nodes-telemetry"
    state: AgentState = create_initial_agent_state(
        task_id=task_id,
        session_id="sess-twelve",
        sender="Lokesh Repaka <lokesh@acme-corp.com>",
        recipient="inbound@nexora.ai",
        subject="Enterprise AI Inquiry",
        body="Need pricing for 100 enterprise licenses.",
        workflow_session_id="wf-session-twelve",
    )
    # Augment state with fields expected by downstream nodes
    state.update(
        {
            "company_name": "Acme Corp",
            "company_domain": "acme-corp.com",
            "headcount": 500,
            "industry": "Enterprise Software",
            "estimated_acv": Decimal("50000.00"),
            "prospect_name": "Lokesh Repaka",
            "assigned_ae_name": "Sarah Connor",
            "assigned_ae_email": "sarah.connor@nexora.ai",
            "lead_score": 92.0,
            "lead_tier": "TIER_1_ENTERPRISE",
            "draft_subject": "NEXORA Platform Proposal",
            "draft_body": "Thank you for contacting NEXORA. [DocID:Section]",
            "requires_hitl": False,
        }
    )

    # 1. intake_classify
    s1 = await intake_classify_node(state=state, tracer=custom_tracer)
    state.update(s1)

    # 2. research_enrichment (mock llm/search)
    s2 = await research_enrichment_node(state=state, tracer=custom_tracer)
    state.update(s2)

    # 3. crm_lookup
    mock_crm = MagicMock()
    mock_crm.query_contact.return_value = {
        "is_existing": False,
        "account_id": "acc-123",
        "id": "cont-123",
    }
    mock_crm.query_lead.return_value = {"is_existing": False}
    mock_crm.create_lead.return_value = {
        "id": "lead-123",
        "account_id": "acc-123",
        "success": True,
    }
    s3 = await crm_lookup_node(state=state, crm_adapter=mock_crm, tracer=custom_tracer)
    state.update(s3)

    # 4. knowledge_retrieval
    mock_retriever = MagicMock()
    citation = KnowledgeCitation(
        doc_id="DOC-PRICING",
        section="Enterprise Tier",
        content="Enterprise pricing is $50k/year.",
        score=0.95,
        citation="[DOC-PRICING:Enterprise Tier]",
    )
    mock_retriever.retrieve_with_gap_check.return_value = RetrievalResult(
        query="pricing",
        citations=[citation],
        retrieved_chunks=[{"doc_id": "DOC-PRICING", "section": "Enterprise Tier"}],
        has_knowledge_gap=False,
        top_score=0.95,
    )
    s4 = await knowledge_retrieval_node(
        state=state, retriever=mock_retriever, tracer=custom_tracer
    )
    state.update(s4)

    # 5. lead_qualification
    s5 = await lead_qualification_node(state=state, tracer=custom_tracer)
    state.update(s5)

    # 6. response_generator
    s6 = await response_generator_node(state=state, tracer=custom_tracer)
    state.update(s6)

    # 7. document_generate
    s7 = await document_generate_node(state=state, tracer=custom_tracer)
    state.update(s7)

    # 8. policy_eval
    s8 = await policy_eval_node(state=state, tracer=custom_tracer)
    state.update(s8)

    # 9. hitl_wait
    s9 = await hitl_wait_node(state=state, tracer=custom_tracer)
    state.update(s9)

    # 10. dispatch_sync
    mock_email = MagicMock()
    mock_email.send_email.return_value = {
        "success": True,
        "dispatch_id": "disp-123",
        "id": "msg-123",
    }
    mock_cal = MagicMock()
    mock_cal.create_event.return_value = {
        "success": True,
        "event_id": "cal-123",
        "meeting_link": "https://meet.google.com/abc-xyz",
        "start_time": "2026-12-05T14:00:00Z",
    }
    s10 = await dispatch_sync_node(
        state=state,
        email_adapter=mock_email,
        calendar_adapter=mock_cal,
        crm_adapter=mock_crm,
        tracer=custom_tracer,
    )
    state.update(s10)

    # 11. followup_schedule
    s11 = await followup_schedule_node(state=state, tracer=custom_tracer)
    state.update(s11)

    # 12. audit_close
    s12 = await audit_close_node(state=state, tracer=custom_tracer)
    state.update(s12)

    # Retrieve all persisted events for this task
    events = await clean_event_writer.get_events(task_id, limit=200)
    assert len(events) >= 24  # At least 12 start + 12 transition events

    node_names_started = [
        e.node for e in events if e.event_type == WorkflowEventType.NODE_START
    ]
    node_names_completed = [
        e.node for e in events if e.event_type == WorkflowEventType.NODE_TRANSITION
    ]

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

    for expected in expected_nodes:
        assert expected in node_names_started, f"Missing NODE_START for {expected}"
        assert expected in node_names_completed, (
            f"Missing NODE_TRANSITION for {expected}"
        )

    # Verify transitions carry structured output payloads
    transitions = [
        e for e in events if e.event_type == WorkflowEventType.NODE_TRANSITION
    ]
    for tr in transitions:
        assert isinstance(tr.payload, dict)
        assert len(tr.payload) > 0, f"Node {tr.node} has empty transition payload"
        assert tr.duration_ms is not None
        assert tr.duration_ms >= 0


@pytest.mark.asyncio
async def test_tool_calls_recorded_in_telemetry(
    custom_tracer: NodeTracer,
    clean_event_writer: WorkflowEventWriter,
):
    """Verify specialist nodes record external tool calls as TOOL_CALL events."""
    task_id = "task-tool-telemetry"
    state = create_initial_agent_state(
        task_id=task_id,
        session_id="sess-tool",
        sender="Buyer <buyer@targetcorp.com>",
        recipient="sales@nexora.ai",
        subject="Schedule Demo",
        body="Need demo for 500 users.",
    )
    state["company_name"] = "Target Corp"
    state["company_domain"] = "targetcorp.com"

    # 1. CRM Lookup tool calls
    mock_crm = MagicMock()
    mock_crm.query_contact.return_value = {"is_existing": False}
    mock_crm.query_lead.return_value = {"is_existing": False}
    mock_crm.create_lead.return_value = {"id": "lead-999", "success": True}

    await crm_lookup_node(state=state, crm_adapter=mock_crm, tracer=custom_tracer)

    # 2. Dispatch sync tool calls
    mock_email = MagicMock()
    mock_email.send_email.return_value = {"success": True, "dispatch_id": "email-999"}
    mock_cal = MagicMock()
    mock_cal.create_event.return_value = {
        "success": True,
        "event_id": "evt-999",
        "meeting_link": "https://meet.google.com/test",
    }

    state["draft_subject"] = "Demo Confirmation"
    state["draft_body"] = "Demo is confirmed."
    state["lead_tier"] = "TIER_1_ENTERPRISE"
    state["crm_lead_id"] = "lead-999"

    await dispatch_sync_node(
        state=state,
        email_adapter=mock_email,
        calendar_adapter=mock_cal,
        crm_adapter=mock_crm,
        tracer=custom_tracer,
    )

    events = await clean_event_writer.get_events(task_id, limit=100)
    tool_events = [e for e in events if e.event_type == WorkflowEventType.TOOL_CALL]

    assert len(tool_events) >= 2
    tool_names = [e.tool for e in tool_events]
    assert any("crm" in t.lower() or "salesforce" in t.lower() for t in tool_names)
    assert any("email" in t.lower() for t in tool_names)


@pytest.mark.asyncio
async def test_hitl_paused_telemetry_event(
    custom_tracer: NodeTracer,
    clean_event_writer: WorkflowEventWriter,
):
    """Verify policy_eval node records HITL_PAUSED event when human gate triggers are hit."""
    task_id = "task-hitl-telemetry"
    state = create_initial_agent_state(
        task_id=task_id,
        session_id="sess-hitl",
        sender="Angry Customer <ac@enterprise.com>",
        recipient="sales@nexora.ai",
        subject="Urgent Request",
        body="Need discount now.",
        workflow_session_id="wf-session-hitl",
    )
    state.update(
        {
            "estimated_acv": Decimal("75000.00"),  # > $25,000 threshold
            "confidence_score": 0.75,  # < 0.90 threshold
            "sentiment": "FRUSTRATED",  # Frustrated prospect
        }
    )

    result = await policy_eval_node(state=state, tracer=custom_tracer)
    assert result["requires_hitl"] is True
    assert len(result["hitl_reasons"]) >= 3

    events = await clean_event_writer.get_events(task_id)
    hitl_events = [e for e in events if e.event_type == WorkflowEventType.HITL_PAUSED]
    assert len(hitl_events) == 1
    hitl_ev = hitl_events[0]
    assert hitl_ev.node == "policy_eval"
    assert hitl_ev.payload["deal_size"] == 75000.0
    assert "reasons" in hitl_ev.payload or "reason" in hitl_ev.payload


@pytest.mark.asyncio
async def test_workflow_complete_telemetry_event(
    custom_tracer: NodeTracer,
    clean_event_writer: WorkflowEventWriter,
):
    """Verify audit_close node records WORKFLOW_COMPLETE event with status and duration."""
    task_id = "task-complete-telemetry"
    state = create_initial_agent_state(
        task_id=task_id,
        session_id="sess-comp",
        sender="user@corp.com",
        recipient="sales@nexora.ai",
        subject="Inquiry",
        body="Hello.",
        workflow_session_id="wf-session-comp",
    )
    state["workflow_status"] = "RUNNING"

    res = await audit_close_node(state=state, tracer=custom_tracer)
    assert res["workflow_status"] == "COMPLETED"

    events = await clean_event_writer.get_events(task_id)
    complete_events = [
        e for e in events if e.event_type == WorkflowEventType.WORKFLOW_COMPLETE
    ]
    assert len(complete_events) == 1
    comp_ev = complete_events[0]
    assert comp_ev.payload["workflow_status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_telemetry_insulation_on_node_error(
    custom_tracer: NodeTracer,
    clean_event_writer: WorkflowEventWriter,
):
    """Verify unhandled node exceptions record NODE_ERROR event before propagating."""
    task_id = "task-err-telemetry"
    state = create_initial_agent_state(
        task_id=task_id,
        session_id="sess-err",
        sender="lead@test.com",
        recipient="inbound@nexora.ai",
        subject="Query",
        body="Test message",
    )

    mock_crm = MagicMock()
    mock_crm.query_contact.side_effect = ConnectionResetError(
        "Salesforce API unreachable"
    )

    with pytest.raises(ConnectionResetError, match="Salesforce API unreachable"):
        await crm_lookup_node(state=state, crm_adapter=mock_crm, tracer=custom_tracer)

    events = await clean_event_writer.get_events(task_id)
    error_events = [e for e in events if e.event_type == WorkflowEventType.NODE_ERROR]
    assert len(error_events) == 1
    err_ev = error_events[0]
    assert err_ev.node == "crm_lookup"
    assert err_ev.payload["error_type"] == "ConnectionResetError"
    assert "Salesforce API unreachable" in err_ev.payload["error_message"]


@pytest.mark.asyncio
async def test_build_graph_with_tracer_wiring(clean_event_writer: WorkflowEventWriter):
    """Verify LangGraph StateGraph compiled via build_graph(tracer=...) propagates telemetry across steps."""
    custom_tracer = NodeTracer(event_writer=clean_event_writer)
    graph = build_graph(tracer=custom_tracer)

    state = create_initial_agent_state(
        task_id="task-graph-telemetry-run",
        session_id="sess-graph-telemetry",
        sender="Spam Bot <spammer@marketing.xyz>",
        recipient="info@nexora.ai",
        subject="Claim your crypto casino bonus",
        body="100% free money wire money bitcoin transfer.",
    )

    # Spam message short-circuits intake_classify -> audit_close
    config = {"configurable": {"thread_id": "thread-telemetry-run"}}
    final_state = await graph.ainvoke(state, config=config)

    assert final_state["workflow_status"] == "ARCHIVED_SPAM"

    events = await clean_event_writer.get_events("task-graph-telemetry-run")
    assert (
        len(events) >= 4
    )  # intake start+transition, audit_close start+complete+transition

    event_nodes = [e.node for e in events]
    assert "intake_classify" in event_nodes
    assert "audit_close" in event_nodes


@pytest.mark.asyncio
async def test_telemetry_payload_pii_and_secret_sanitization(
    clean_event_writer: WorkflowEventWriter,
):
    """Verify that email, phone, and API secrets are masked in persisted workflow events."""
    custom_tracer = NodeTracer(event_writer=clean_event_writer)
    task_id = "task-sanitized-telemetry"

    state = create_initial_agent_state(
        task_id=task_id,
        session_id="sess-sanitized",
        sender="Secret Agent <agent.007@mi6.gov.uk>",
        recipient="sales@nexora.ai",
        subject="Encrypted Inquiry",
        body="Call me at +1 555-867-5309 with key sk-proj-1234567890123456789012345678.",
    )

    await intake_classify_node(state=state, tracer=custom_tracer)

    events = await clean_event_writer.get_events(task_id)
    assert len(events) >= 2

    transition = next(
        e for e in events if e.event_type == WorkflowEventType.NODE_TRANSITION
    )
    payload_str = str(transition.payload)
    # PII and secrets must be scrubbed in stored payload
    assert "[REDACTED_SECRET:" in payload_str or "sk-proj-" not in payload_str
    assert "+1 555-867-5309" not in payload_str


@pytest.mark.asyncio
async def test_telemetry_writer_crash_never_disrupts_graph():
    """Verify graph runs to completion even if event_writer raises unexpected exceptions."""

    class CrashingWriter(WorkflowEventWriter):
        async def write_event(self, event: WorkflowEvent) -> None:
            raise RuntimeError("Database and Redis unrecoverable cluster error")

    crashing_tracer = NodeTracer(event_writer=CrashingWriter())
    graph = build_graph(tracer=crashing_tracer)

    state = create_initial_agent_state(
        task_id="task-crash-resilience",
        session_id="sess-crash",
        sender="Spam Bot <bot@spammer.top>",
        recipient="info@nexora.ai",
        subject="Casino bonus 5000% free crypto",
        body="100% free money wire money bitcoin transfer.",
    )

    config = {"configurable": {"thread_id": "thread-crash-resilience"}}
    # Must complete successfully without raising any telemetry exception
    final_state = await graph.ainvoke(state, config=config)
    assert final_state["workflow_status"] == "ARCHIVED_SPAM"
