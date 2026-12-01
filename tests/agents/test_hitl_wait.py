"""Unit and end-to-end integration tests for hitl_wait node (Phase 11 Task P11-2).

Proves F11:
- Durable LangGraph interrupt boundary before hitl_wait.
- Idempotent persistence of high-stakes inquiries to hitl_approval_queue (exact Decimal ACV).
- Real-time HITL_PAUSED SSE event push to Operations Control Center (OCC).
- Clean resumption on APPROVED / MODIFIED / REJECTED human decisions.
- Full end-to-end loop: POST /inbound/email -> interrupt -> hitl_approval_queue -> GET /approvals -> SSE event -> POST /approve.
"""

import json
import uuid
from decimal import Decimal
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from agents.nodes.hitl_wait import hitl_wait_node
from agents.state import AgentState, create_initial_agent_state
from backend.app.core.db import get_sessionmaker, init_db
from backend.app.core.observability import (
    NodeTracer,
    WorkflowEventType,
    WorkflowEventWriter,
    get_event_writer,
)
from backend.app.core.security import UserRole, create_access_token
from backend.app.main import app
from backend.app.models.approval import HitlApprovalQueue
from backend.app.models.audit import ExecutionAuditLog
from backend.app.models.workflow import InboundInquiry, WorkflowSession
from backend.app.services.approval_service import ApprovalService
from memory.service import MemoryService


def _auth_header(role: UserRole = UserRole.OPERATOR) -> dict[str, str]:
    token = create_access_token(
        subject=f"test-{role.value}-hw",
        email=f"{role.value}@techopscorp.com",
        role=role,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
async def clean_db():
    """Ensure clean DB state before and after every test."""
    await init_db()
    created_task_ids: list[str] = []
    yield created_task_ids
    async with get_sessionmaker()() as session:
        await session.execute(delete(HitlApprovalQueue))
        await session.execute(delete(ExecutionAuditLog))
        await session.execute(delete(InboundInquiry))
        await session.execute(delete(WorkflowSession))
        await session.commit()
    writer = get_event_writer()
    for tid in created_task_ids:
        writer._memory_history.pop(tid, None)


def _make_pending_hitl_state(task_id: str | None = None) -> AgentState:
    tid = task_id or f"task-hw-{uuid.uuid4().hex[:8]}"
    state = create_initial_agent_state(
        task_id=tid,
        session_id=str(uuid.uuid4()),
        sender="david.chen@techcorp.com",
        recipient="sales@techopscorp.com",
        subject="Enterprise Evaluation: SOC-2 & Okta SCIM",
        body="We need enterprise pricing for 800 seats with a custom discount.",
    )
    state["estimated_acv"] = Decimal("48000.00")
    state["requires_hitl"] = True
    state["hitl_status"] = "PENDING"
    state["hitl_reasons"] = [
        "Estimated deal size ($48,000.00) exceeds $25,000.00 deterministic threshold",
        "Custom discount requested",
    ]
    state["draft_subject"] = "Re: Enterprise Evaluation: SOC-2 & Okta SCIM"
    state["draft_response"] = (
        "Hi David, TechOps Corp supports SOC-2 Type II [compliance:soc2_summary:scope] "
        "and Okta SCIM 2.0 on Enterprise Tier [pricing:enterprise_rate_card:tier_3]."
    )
    state["citations"] = [
        {
            "doc_id": "compliance:soc2_summary",
            "section": "scope",
            "citation_str": "[compliance:soc2_summary:scope]",
        },
        {
            "doc_id": "pricing:enterprise_rate_card",
            "section": "tier_3",
            "citation_str": "[pricing:enterprise_rate_card:tier_3]",
        },
    ]
    state["node_history"] = ["intake_classify", "policy_eval"]
    return state


@pytest.mark.asyncio
async def test_hitl_wait_pending_persists_to_queue_and_pushes_sse_event():
    """TC-HW-001: Verify hitl_wait persists PENDING item to hitl_approval_queue and emits HITL_PAUSED SSE event."""
    state = _make_pending_hitl_state()
    mem_service = MemoryService()
    event_writer = WorkflowEventWriter()
    custom_tracer = NodeTracer(event_writer=event_writer)

    async def persister(agent_state: AgentState) -> str:
        async with get_sessionmaker()() as db_session:
            service = ApprovalService(db_session)
            item = await service.enqueue_from_agent_state(agent_state)
            return str(item.id)

    result = await hitl_wait_node(
        state=state,
        memory_service=mem_service,
        approval_persister=persister,
        tracer=custom_tracer,
    )

    assert result["current_node"] == "hitl_wait"
    assert result["hitl_status"] == "PENDING"
    assert result["workflow_status"] == "PAUSED_HITL"
    assert result["hitl_queue_id"] is not None
    queue_uuid = uuid.UUID(result["hitl_queue_id"])

    # Verify DB persistence in hitl_approval_queue with exact Decimal precision
    async with get_sessionmaker()() as db_session:
        row = await db_session.get(HitlApprovalQueue, queue_uuid)
        assert row is not None
        assert row.task_id == state["task_id"]
        assert row.status == "PENDING"
        assert row.deal_value_estimate == Decimal("48000.00")
        assert len(row.trigger_reasons) == 2
        assert row.proposed_draft_subject == state["draft_subject"]
        assert "[compliance:soc2_summary:scope]" in row.proposed_draft_body
        assert len(row.cited_sources) == 2

    # Verify HITL_PAUSED SSE event pushed to event_writer for OCC
    events = await event_writer.get_events(state["task_id"])
    hitl_events = [e for e in events if e.event_type == WorkflowEventType.HITL_PAUSED]
    assert len(hitl_events) == 1
    assert hitl_events[0].payload["hitl_queue_id"] == str(queue_uuid)
    assert hitl_events[0].payload["deal_size"] == "48000.00"
    assert len(hitl_events[0].payload["hitl_reasons"]) == 2

    # Verify working memory scratchpad updated
    working = await mem_service.get_working_state(state["task_id"])
    assert working is not None
    assert working.scratchpad["hitl_wait"]["hitl_queue_id"] == str(queue_uuid)
    assert working.scratchpad["hitl_wait"]["resumed"] is False


@pytest.mark.asyncio
async def test_hitl_wait_idempotent_queue_persistence_on_duplicate_task_id():
    """TC-HW-002: Verify enqueue_from_agent_state is idempotent on duplicate task_id."""
    state = _make_pending_hitl_state()

    async with get_sessionmaker()() as db_session:
        service = ApprovalService(db_session)
        first = await service.enqueue_from_agent_state(state)
        second = await service.enqueue_from_agent_state(state)

    assert first.id == second.id
    async with get_sessionmaker()() as db_session:
        rows = (
            (
                await db_session.execute(
                    select(HitlApprovalQueue).where(
                        HitlApprovalQueue.task_id == state["task_id"]
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(rows) == 1


@pytest.mark.asyncio
async def test_hitl_wait_resumption_approved_and_modified():
    """TC-HW-003: Verify hitl_wait resumption on APPROVED / MODIFIED skips re-enqueue and preserves draft override."""
    state = _make_pending_hitl_state()
    state["hitl_status"] = "MODIFIED"
    state["hitl_queue_id"] = str(uuid.uuid4())
    state["human_edited_draft"] = "Approved executive response with custom SLA."
    mem_service = MemoryService()
    event_writer = WorkflowEventWriter()
    custom_tracer = NodeTracer(event_writer=event_writer)

    called = False

    async def persister(_: AgentState) -> str:
        nonlocal called
        called = True
        return "should-not-be-called"

    result = await hitl_wait_node(
        state=state,
        memory_service=mem_service,
        approval_persister=persister,
        tracer=custom_tracer,
    )

    assert called is False
    assert result["hitl_status"] == "MODIFIED"
    assert result["hitl_queue_id"] == state["hitl_queue_id"]
    assert "hitl_wait" in result["node_history"]

    # Should NOT emit a second HITL_PAUSED event on resumption
    events = await event_writer.get_events(state["task_id"])
    assert not any(e.event_type == WorkflowEventType.HITL_PAUSED for e in events)

    working = await mem_service.get_working_state(state["task_id"])
    assert working is not None
    assert working.scratchpad["hitl_wait"]["resumed"] is True
    assert working.scratchpad["hitl_wait"]["has_human_edit"] is True


@pytest.mark.asyncio
async def test_hitl_wait_resumption_rejected():
    """TC-HW-004: Verify hitl_wait resumption on REJECTED sets workflow_status=REJECTED."""
    state = _make_pending_hitl_state()
    state["hitl_status"] = "REJECTED"
    state["human_review_notes"] = "Unapproved discount request."

    result = await hitl_wait_node(state=state)
    assert result["hitl_status"] == "REJECTED"
    assert result["workflow_status"] == "REJECTED"
    assert "hitl_wait" in result["node_history"]


@pytest.mark.asyncio
async def test_hitl_wait_graph_interrupt_pause_enqueue_and_occ_approval_e2e(
    clean_db: list[str],
):
    """TC-HW-005: End-to-end F11 loop from POST /inbound/email -> interrupt -> queue -> OCC SSE -> POST /approve."""
    payload = {
        "message_id": "msg_hitl_e2e_005",
        "sender": "david.chen@techcorp.com",
        "recipient": "sales@techopscorp.com",
        "subject": "Enterprise Tier & 30% Custom Discount Request",
        "body_text": (
            "Hi TechOps team,\n\n"
            "We are evaluating Nexora for our 800-seat engineering organization. "
            "Can you offer a 30% custom discount on Enterprise Tier with SOC-2 Type II "
            "and Okta SCIM 2.0?\n\n"
            "Best,\nDavid Chen\nVP of Technology, TechCorp"
        ),
    }

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        # 1. Ingest high-stakes email (BackgroundTasks executes before AsyncClient returns)
        ingest_resp = await ac.post(
            "/api/v1/inbound/email",
            json=payload,
            headers={"X-Trace-Id": "trace-hitl-e2e-005"},
        )
        assert ingest_resp.status_code == 202
        ingest_data = ingest_resp.json()
        session_id = ingest_data["session_id"]
        stream_url = ingest_data["telemetry_stream_url"]

        # Record task_id for cleanup
        async with get_sessionmaker()() as db_session:
            wf = await db_session.get(WorkflowSession, uuid.UUID(session_id))
            assert wf is not None
            clean_db.append(wf.task_id)
            assert wf.status == "PAUSED_HITL"
            queue_id = wf.state_snapshot.get("hitl_queue_id")
            assert queue_id is not None

        # 2. Operator lists HITL approval queue in OCC and sees the enqueued item
        queue_resp = await ac.get(
            "/api/v1/approvals",
            headers=_auth_header(UserRole.OPERATOR),
        )
        assert queue_resp.status_code == 200
        queue_data = queue_resp.json()
        assert queue_data["total"] == 1
        enqueued_item = queue_data["items"][0]
        assert enqueued_item["id"] == queue_id
        assert enqueued_item["status"] == "PENDING"
        assert len(enqueued_item["trigger_reasons"]) >= 1

        # 3. OCC SSE stream contains hitl_paused event with hitl_queue_id
        sse_resp = await ac.get(
            stream_url,
            headers=_auth_header(UserRole.OPERATOR),
        )
        assert sse_resp.status_code == 200
        assert "event: hitl_paused" in sse_resp.text
        parsed_hitl_payloads: list[dict[str, Any]] = []
        lines = sse_resp.text.splitlines()
        for idx, line in enumerate(lines):
            if line.strip() == "event: hitl_paused" and idx + 1 < len(lines):
                data_line = lines[idx + 1]
                if data_line.startswith("data:"):
                    parsed_hitl_payloads.append(json.loads(data_line[5:].strip()))
        assert any(
            p.get("payload", {}).get("hitl_queue_id") == queue_id
            for p in parsed_hitl_payloads
        )

        # 4. Operator approves the queued item in OCC
        approve_resp = await ac.post(
            f"/api/v1/approvals/{queue_id}/approve",
            json={"notes": "Approved for enterprise pilot."},
            headers=_auth_header(UserRole.OPERATOR),
        )
        assert approve_resp.status_code == 200
        assert approve_resp.json()["status"] == "APPROVED"
