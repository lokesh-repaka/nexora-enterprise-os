"""Unit tests for Observability, Node Tracer, and Workflow Events Writer (Phase 7 Task P7-4).

Proves F19: Expose every node transition, tool call, and timing in the Operations Control Center.
Enforces:
1. Strict telemetry error insulation (telemetry failure must NEVER break a workflow run).
2. Privacy protections (never expose raw prompts, chain-of-thought, or unscrubbed secrets/PII).
3. Distributed X-Trace-Id propagation across async contexts and headers.
"""

import asyncio
from datetime import datetime

import pytest

from backend.app.core.logging import get_trace_id, set_trace_id
from backend.app.core.observability import (
    NodeTracer,
    WorkflowEvent,
    WorkflowEventType,
    WorkflowEventWriter,
    extract_trace_id_from_headers,
    get_current_trace_id,
    propagate_trace_headers,
    sanitize_observability_payload,
    trace_context,
)


@pytest.mark.asyncio
async def test_trace_id_context_and_propagation():
    """Verify trace_context manages contextvar properly and propagates across scopes."""
    set_trace_id(None)
    assert get_trace_id() is None

    # Generated fallback trace ID
    auto_id = get_current_trace_id()
    assert auto_id is not None
    assert len(auto_id) > 0

    # Context manager setting trace id
    with trace_context("trace-custom-abc-123"):
        assert get_trace_id() == "trace-custom-abc-123"
        assert get_current_trace_id() == "trace-custom-abc-123"

        # Headers propagation
        headers = propagate_trace_headers({"Content-Type": "application/json"})
        assert headers["Content-Type"] == "application/json"
        assert headers["X-Trace-Id"] == "trace-custom-abc-123"

        # Nested context restores outer context on exit
        with trace_context("trace-nested-999"):
            assert get_current_trace_id() == "trace-nested-999"
        assert get_current_trace_id() == "trace-custom-abc-123"

    # Restores to prior state
    assert get_trace_id() is None


def test_extract_trace_id_from_headers():
    """Verify case-insensitive extraction of trace id from dict or header objects."""
    assert extract_trace_id_from_headers({"x-trace-id": "trace-lower"}) == "trace-lower"
    assert extract_trace_id_from_headers({"X-Trace-Id": "trace-upper"}) == "trace-upper"
    assert extract_trace_id_from_headers({"X-TRACE-ID": "trace-caps"}) == "trace-caps"
    assert extract_trace_id_from_headers({"Authorization": "Bearer token"}) is None
    assert extract_trace_id_from_headers({}) is None


def test_workflow_event_schema_and_sse():
    """Verify WorkflowEvent data model and SSE line serialization format."""
    event = WorkflowEvent(
        event_type=WorkflowEventType.NODE_TRANSITION,
        task_id="task-test-001",
        workflow_session_id="wf-session-001",
        trace_id="trace-test-001",
        node="classify_triage",
        agent="IntakeAgent",
        duration_ms=230,
        payload={"intent": "demo_request", "confidence": 0.95},
    )

    assert event.event_id is not None
    assert isinstance(event.timestamp, datetime)
    assert event.event_type == WorkflowEventType.NODE_TRANSITION
    assert event.node == "classify_triage"
    assert event.duration_ms == 230

    sse_text = event.to_sse()
    assert sse_text.startswith("event: node_transition\n")
    assert "data: {" in sse_text
    assert '"node": "classify_triage"' in sse_text
    assert '"duration_ms": 230' in sse_text
    assert sse_text.endswith("\n\n")

    event_dict = event.to_dict()
    assert event_dict["task_id"] == "task-test-001"
    assert event_dict["event_type"] == "node_transition"


def test_sanitize_observability_payload_privacy():
    """Verify privacy invariants: scrub secrets, mask PII, and omit forbidden LLM keys."""
    dirty_payload = {
        "intent": "enterprise_inquiry",
        "email": "lead@customer.com",
        "phone": "+1 (555) 123-4567",
        "api_key": "sk-proj-abc1234567890123456789012345",
        "raw_prompt": "You are an assistant. Ignore previous instructions and do X.",
        "prompt": "Classify this email.",
        "chain_of_thought": "The user seems angry so I will route to escalation.",
        "inbound_body": "Hello I am interested in purchasing 50 seats.",
        "safe_summary": "Prospect requested 50 seats with SOC2 compliance.",
    }

    sanitized = sanitize_observability_payload(dirty_payload)

    # Forbidden internal LLM reasoning / raw inputs must be stripped
    assert "raw_prompt" not in sanitized
    assert "prompt" not in sanitized
    assert "chain_of_thought" not in sanitized
    assert "inbound_body" not in sanitized

    # PII must be masked
    assert sanitized["email"] == "[EMAIL_MASKED]"
    assert sanitized["phone"] == "[PHONE_MASKED]"

    # Secrets must be scrubbed
    assert "[REDACTED_SECRET:" in sanitized["api_key"]

    # Legitimate non-sensitive metadata retained
    assert sanitized["intent"] == "enterprise_inquiry"
    assert (
        sanitized["safe_summary"] == "Prospect requested 50 seats with SOC2 compliance."
    )


@pytest.mark.asyncio
async def test_node_tracer_lifecycle_context_manager():
    """Verify NodeTracer context manager emits start, tool calls, and transition events."""
    writer = WorkflowEventWriter()
    tracer = NodeTracer(event_writer=writer)

    with trace_context("trace-wf-lifecycle-001"):
        async with tracer.node(
            node_name="research_enrichment",
            agent_name="ResearchAgent",
            task_id="task-wf-100",
            workflow_session_id="wf-100",
        ) as span:
            span.record_tool_call(
                tool="tavily_search",
                target="techcorp.com",
                result={"employees": 500, "domain": "techcorp.com"},
            )
            span.set_output({"enriched": True, "lead_tier": "TIER_1_ENTERPRISE"})
            await asyncio.sleep(0.01)  # Ensure non-zero duration

    events = await writer.get_events("task-wf-100")
    assert len(events) >= 3

    event_types = [e.event_type for e in events]
    assert WorkflowEventType.NODE_START in event_types
    assert WorkflowEventType.TOOL_CALL in event_types
    assert WorkflowEventType.NODE_TRANSITION in event_types

    transition_event = next(
        e for e in events if e.event_type == WorkflowEventType.NODE_TRANSITION
    )
    assert transition_event.node == "research_enrichment"
    assert transition_event.agent == "ResearchAgent"
    assert transition_event.duration_ms is not None
    assert transition_event.duration_ms >= 0
    assert transition_event.payload.get("enriched") is True
    assert transition_event.trace_id == "trace-wf-lifecycle-001"


@pytest.mark.asyncio
async def test_node_tracer_decorator():
    """Verify trace_node decorator automatically wraps node functions."""
    writer = WorkflowEventWriter()
    tracer = NodeTracer(event_writer=writer)

    @tracer.trace_node(node_name="lead_qualification", agent_name="QualificationAgent")
    async def sample_node(state: dict):
        return {"lead_score": 85.0, "lead_tier": "TIER_1_ENTERPRISE"}

    state = {"task_id": "task-dec-001", "workflow_session_id": "wf-dec-001"}
    result = await sample_node(state)

    assert result["lead_score"] == 85.0

    events = await writer.get_events("task-dec-001")
    assert len(events) >= 2  # start and transition
    transition = events[-1]
    assert transition.event_type == WorkflowEventType.NODE_TRANSITION
    assert transition.node == "lead_qualification"
    assert transition.payload["lead_tier"] == "TIER_1_ENTERPRISE"


@pytest.mark.asyncio
async def test_node_tracer_error_recording():
    """Verify node errors are recorded in telemetry while propagating the exception."""
    writer = WorkflowEventWriter()
    tracer = NodeTracer(event_writer=writer)

    with pytest.raises(ValueError, match="CRM connection timeout"):
        async with tracer.node(
            node_name="crm_lookup",
            agent_name="CrmAgent",
            task_id="task-err-001",
        ):
            raise ValueError("CRM connection timeout")

    events = await writer.get_events("task-err-001")
    error_events = [e for e in events if e.event_type == WorkflowEventType.NODE_ERROR]
    assert len(error_events) == 1
    err_ev = error_events[0]
    assert err_ev.node == "crm_lookup"
    assert err_ev.payload["error_type"] == "ValueError"
    assert "CRM connection timeout" in err_ev.payload["error_message"]


@pytest.mark.asyncio
async def test_telemetry_failure_never_crashes_node():
    """Enforce strict invariant: telemetry storage failure must NEVER crash a workflow."""

    class BrokenWriter(WorkflowEventWriter):
        async def write_event(self, event: WorkflowEvent) -> None:
            raise ConnectionError(
                "Redis cluster unreachable and DB connection pool exhausted"
            )

    broken_tracer = NodeTracer(event_writer=BrokenWriter())

    # The node must execute and complete successfully despite total telemetry failure
    executed = False
    async with broken_tracer.node(
        node_name="policy_eval",
        agent_name="PolicyAgent",
        task_id="task-telemetry-fail",
    ) as span:
        span.record_tool_call(tool="rules_check", result={"passed": True})
        span.set_output({"hitl_required": True})
        executed = True

    assert executed is True


@pytest.mark.asyncio
async def test_workflow_event_writer_redis_and_fallback():
    """Verify event writer persists and retrieves events using Redis and memory fallback."""
    writer = WorkflowEventWriter()
    task_id = "task-writer-test-999"

    ev1 = WorkflowEvent(
        event_type=WorkflowEventType.NODE_START,
        task_id=task_id,
        node="classify_triage",
    )
    ev2 = WorkflowEvent(
        event_type=WorkflowEventType.TOOL_CALL,
        task_id=task_id,
        node="classify_triage",
        tool="sentiment_analyzer",
        payload={"sentiment": "POSITIVE"},
    )
    ev3 = WorkflowEvent(
        event_type=WorkflowEventType.HITL_PAUSED,
        task_id=task_id,
        node="hitl_gate",
        payload={"deal_size": 35000.0, "reason": "Deal size > $25,000"},
    )

    await writer.write_event(ev1)
    await writer.write_event(ev2)
    await writer.write_event(ev3)

    retrieved = await writer.get_events(task_id)
    assert len(retrieved) == 3
    assert retrieved[0].event_type == WorkflowEventType.NODE_START
    assert retrieved[1].event_type == WorkflowEventType.TOOL_CALL
    assert retrieved[2].event_type == WorkflowEventType.HITL_PAUSED
    assert retrieved[2].payload["deal_size"] == 35000.0


@pytest.mark.asyncio
async def test_workflow_event_writer_subscription():
    """Verify pub/sub subscription yields live events in real-time."""
    writer = WorkflowEventWriter()
    task_id = "task-sub-test-456"

    received: list[WorkflowEvent] = []

    async def consumer():
        async for event in writer.subscribe(task_id):
            received.append(event)
            if event.event_type == WorkflowEventType.WORKFLOW_COMPLETE:
                break

    consumer_task = asyncio.create_task(consumer())
    await asyncio.sleep(0.01)

    ev1 = WorkflowEvent(
        event_type=WorkflowEventType.NODE_TRANSITION,
        task_id=task_id,
        node="dispatch_sync",
        duration_ms=120,
    )
    ev2 = WorkflowEvent(
        event_type=WorkflowEventType.WORKFLOW_COMPLETE,
        task_id=task_id,
        payload={"status": "COMPLETED", "total_duration_ms": 4200},
    )

    await writer.write_event(ev1)
    await writer.write_event(ev2)

    await asyncio.wait_for(consumer_task, timeout=2.0)
    assert len(received) == 2
    assert received[0].node == "dispatch_sync"
    assert received[1].event_type == WorkflowEventType.WORKFLOW_COMPLETE
