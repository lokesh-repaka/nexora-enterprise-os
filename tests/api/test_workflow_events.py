"""API integration tests for Workflow polling and SSE event stream (Phase 10 Task P10-4).

Proves F1 & F19:
- GET /api/v1/workflows/{id}: Polling endpoint normalizing live LangGraph AgentState snapshots.
- GET /api/v1/workflows/{id}/events: Server-Sent Events (SSE) stream with historical replay,
  Last-Event-ID resumption, live pub/sub streaming, PII sanitization, and clean termination.
"""

import asyncio
import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from backend.app.core.db import get_sessionmaker, init_db
from backend.app.core.observability import (
    WorkflowEvent,
    WorkflowEventType,
    get_event_writer,
)
from backend.app.core.security import UserRole, create_access_token
from backend.app.main import app
from backend.app.models.workflow import InboundInquiry, WorkflowSession

client = TestClient(app)


def get_auth_header(role: UserRole = UserRole.VIEWER) -> dict[str, str]:
    """Generate signed Bearer auth header for a given RBAC role."""
    token = create_access_token(
        subject=f"test-{role.value}-id",
        email=f"{role.value}@techopscorp.com",
        role=role,
    )
    return {"Authorization": f"Bearer {token}"}


def parse_sse_stream(raw_text: str) -> list[dict[str, Any]]:
    """Parse raw text/event-stream body into structured SSE frames."""
    frames: list[dict[str, Any]] = []
    current_id: str | None = None
    current_event: str | None = None
    current_data_lines: list[str] = []

    for line in raw_text.splitlines():
        if line == "":
            if current_event is not None or current_data_lines:
                raw_data = "\n".join(current_data_lines)
                parsed_data = json.loads(raw_data) if raw_data else {}
                frames.append(
                    {"id": current_id, "event": current_event, "data": parsed_data}
                )
                current_id = None
                current_event = None
                current_data_lines = []
        elif line.startswith(":"):
            # SSE keepalive comment
            continue
        elif line.startswith("id:"):
            current_id = line.split(":", 1)[1].strip()
        elif line.startswith("event:"):
            current_event = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            current_data_lines.append(line.split(":", 1)[1].strip())

    # Flush trailing frame if stream ended without final blank line
    if current_event is not None or current_data_lines:
        raw_data = "\n".join(current_data_lines)
        parsed_data = json.loads(raw_data) if raw_data else {}
        frames.append({"id": current_id, "event": current_event, "data": parsed_data})

    return frames


@pytest.fixture(autouse=True)
async def isolated_db_and_events():
    """Initialize DB and clean up test workflow rows after each test."""
    await init_db()
    created_task_ids: list[str] = []
    yield created_task_ids
    async with get_sessionmaker()() as session:
        await session.execute(delete(InboundInquiry))
        await session.execute(delete(WorkflowSession))
        await session.commit()
    writer = get_event_writer()
    for tid in created_task_ids:
        writer._memory_history.pop(tid, None)


async def _create_workflow_session(
    *,
    status: str = "COMPLETED",
    current_node: str = "audit_close",
    state_snapshot: dict[str, Any] | None = None,
    task_id: str | None = None,
) -> WorkflowSession:
    """Helper to insert a WorkflowSession row directly for integration tests."""
    wf_id = uuid.uuid4()
    tid = task_id or f"task-sse-{wf_id.hex[:10]}"
    wf = WorkflowSession(
        id=wf_id,
        task_id=tid,
        status=status,
        current_node=current_node,
        state_snapshot=state_snapshot or {},
    )
    async with get_sessionmaker()() as session:
        session.add(wf)
        await session.commit()
    return wf


@pytest.mark.asyncio
async def test_workflow_events_unauthenticated_returns_401(
    isolated_db_and_events: list[str],
):
    """TC-SSE-001: Verify SSE stream endpoint rejects unauthenticated requests with 401."""
    wf = await _create_workflow_session(status="COMPLETED")
    isolated_db_and_events.append(wf.task_id)

    resp = client.get(f"/api/v1/workflows/{wf.id}/events")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_workflow_events_accessible_by_all_roles(
    isolated_db_and_events: list[str],
):
    """TC-SSE-002: Verify viewer, sdr, operator, and admin roles can access SSE event stream."""
    wf = await _create_workflow_session(status="COMPLETED")
    isolated_db_and_events.append(wf.task_id)

    for role in [UserRole.VIEWER, UserRole.SDR, UserRole.OPERATOR, UserRole.ADMIN]:
        resp = client.get(
            f"/api/v1/workflows/{wf.id}/events",
            headers=get_auth_header(role),
        )
        assert resp.status_code == 200, f"Role {role} failed with {resp.status_code}"
        assert resp.headers["content-type"].startswith("text/event-stream")
        assert resp.headers.get("cache-control") == "no-cache"
        assert resp.headers.get("x-accel-buffering") == "no"


def test_workflow_events_nonexistent_returns_404():
    """TC-SSE-003: Verify requesting SSE stream for unknown workflow ID returns 404."""
    random_id = uuid.uuid4()
    resp = client.get(
        f"/api/v1/workflows/{random_id}/events",
        headers=get_auth_header(UserRole.VIEWER),
    )
    assert resp.status_code == 404
    assert str(random_id) in resp.json()["detail"]


@pytest.mark.asyncio
async def test_workflow_events_replay_historical_sse_format(
    isolated_db_and_events: list[str],
):
    """TC-SSE-004: Verify historical events replay in canonical SSE format with PII masking."""
    wf = await _create_workflow_session(status="COMPLETED")
    isolated_db_and_events.append(wf.task_id)

    writer = get_event_writer()
    events_to_write = [
        WorkflowEvent(
            event_type=WorkflowEventType.NODE_START,
            task_id=wf.task_id,
            workflow_session_id=str(wf.id),
            trace_id="trace-sse-004",
            node="intake_classify",
            agent="EmailAgent",
            payload={"sender": "david.chen@techcorp.com"},
        ),
        WorkflowEvent(
            event_type=WorkflowEventType.TOOL_CALL,
            task_id=wf.task_id,
            workflow_session_id=str(wf.id),
            trace_id="trace-sse-004",
            node="crm_lookup",
            agent="CRMAgent",
            tool="crm_lookup",
            payload={"target": "techcorp.com", "result": "net_new"},
        ),
        WorkflowEvent(
            event_type=WorkflowEventType.NODE_TRANSITION,
            task_id=wf.task_id,
            workflow_session_id=str(wf.id),
            trace_id="trace-sse-004",
            node="intake_classify",
            agent="EmailAgent",
            duration_ms=230,
            payload={"intent": "enterprise_inquiry"},
        ),
        WorkflowEvent(
            event_type=WorkflowEventType.WORKFLOW_COMPLETE,
            task_id=wf.task_id,
            workflow_session_id=str(wf.id),
            trace_id="trace-sse-004",
            node="audit_close",
            agent="SupervisorAgent",
            duration_ms=4200,
            payload={"status": "COMPLETED"},
        ),
    ]
    for ev in events_to_write:
        await writer.write_event(ev)

    resp = client.get(
        f"/api/v1/workflows/{wf.id}/events",
        headers=get_auth_header(UserRole.VIEWER),
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")

    frames = parse_sse_stream(resp.text)
    assert len(frames) == 4
    assert [f["event"] for f in frames] == [
        "node_start",
        "tool_call",
        "node_transition",
        "workflow_complete",
    ]
    assert frames[1]["data"]["tool"] == "crm_lookup"
    assert frames[2]["data"]["duration_ms"] == 230
    assert frames[3]["data"]["payload"]["status"] == "COMPLETED"
    # Verify PII masking applied by observability writer
    assert "david.chen@techcorp.com" not in resp.text


@pytest.mark.asyncio
async def test_workflow_events_last_event_id_reconnection(
    isolated_db_and_events: list[str],
):
    """TC-SSE-005: Verify Last-Event-ID header resumes stream without replaying prior events."""
    wf = await _create_workflow_session(status="COMPLETED")
    isolated_db_and_events.append(wf.task_id)

    writer = get_event_writer()
    ev1 = WorkflowEvent(
        event_id="evt-001",
        event_type=WorkflowEventType.NODE_START,
        task_id=wf.task_id,
        node="intake_classify",
    )
    ev2 = WorkflowEvent(
        event_id="evt-002",
        event_type=WorkflowEventType.NODE_TRANSITION,
        task_id=wf.task_id,
        node="intake_classify",
        duration_ms=110,
    )
    ev3 = WorkflowEvent(
        event_id="evt-003",
        event_type=WorkflowEventType.WORKFLOW_COMPLETE,
        task_id=wf.task_id,
        node="audit_close",
        payload={"status": "COMPLETED"},
    )
    for ev in (ev1, ev2, ev3):
        await writer.write_event(ev)

    headers = get_auth_header(UserRole.OPERATOR)
    headers["Last-Event-ID"] = "evt-002"
    resp = client.get(f"/api/v1/workflows/{wf.id}/events", headers=headers)

    assert resp.status_code == 200
    frames = parse_sse_stream(resp.text)
    assert len(frames) == 1
    assert frames[0]["id"] == "evt-003"
    assert frames[0]["event"] == "workflow_complete"
    assert frames[0]["data"]["event_id"] == "evt-003"


@pytest.mark.asyncio
async def test_workflow_events_live_streaming_subscription(
    isolated_db_and_events: list[str],
):
    """TC-SSE-006: Verify live pub/sub events stream in real time for a RUNNING workflow."""
    wf = await _create_workflow_session(
        status="RUNNING", current_node="intake_classify"
    )
    isolated_db_and_events.append(wf.task_id)

    writer = get_event_writer()
    # Emit one historical event before client connects
    await writer.write_event(
        WorkflowEvent(
            event_id="live-evt-1",
            event_type=WorkflowEventType.NODE_START,
            task_id=wf.task_id,
            node="intake_classify",
        )
    )

    async def emit_live_events() -> None:
        await asyncio.sleep(0.05)
        await writer.write_event(
            WorkflowEvent(
                event_id="live-evt-2",
                event_type=WorkflowEventType.TOOL_CALL,
                task_id=wf.task_id,
                node="research_enrichment",
                tool="tavily_search",
                payload={"target": "techcorp.com"},
            )
        )
        await asyncio.sleep(0.03)
        await writer.write_event(
            WorkflowEvent(
                event_id="live-evt-3",
                event_type=WorkflowEventType.WORKFLOW_COMPLETE,
                task_id=wf.task_id,
                node="audit_close",
                payload={"status": "COMPLETED"},
            )
        )

    emitter_task = asyncio.create_task(emit_live_events())

    received_chunks: list[str] = []
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac,
        ac.stream(
            "GET",
            f"/api/v1/workflows/{wf.id}/events",
            headers=get_auth_header(UserRole.VIEWER),
        ) as response,
    ):
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        async for chunk in response.aiter_text():
            received_chunks.append(chunk)

    await emitter_task

    frames = parse_sse_stream("".join(received_chunks))
    assert [f["data"]["event_id"] for f in frames] == [
        "live-evt-1",
        "live-evt-2",
        "live-evt-3",
    ]
    assert [f["event"] for f in frames] == [
        "node_start",
        "tool_call",
        "workflow_complete",
    ]


@pytest.mark.asyncio
async def test_workflow_events_paused_hitl_stream_terminates_cleanly(
    isolated_db_and_events: list[str],
):
    """TC-SSE-007: Verify SSE stream for PAUSED_HITL workflow replays hitl_paused and closes."""
    wf = await _create_workflow_session(status="PAUSED_HITL", current_node="hitl_wait")
    isolated_db_and_events.append(wf.task_id)

    writer = get_event_writer()
    await writer.write_event(
        WorkflowEvent(
            event_type=WorkflowEventType.NODE_TRANSITION,
            task_id=wf.task_id,
            node="policy_eval",
            duration_ms=42,
            payload={"requires_hitl": True},
        )
    )
    await writer.write_event(
        WorkflowEvent(
            event_type=WorkflowEventType.HITL_PAUSED,
            task_id=wf.task_id,
            node="policy_eval",
            payload={"deal_size": "48000.00", "reason": "Deal exceeds $25,000"},
        )
    )

    resp = client.get(
        f"/api/v1/workflows/{wf.id}/events",
        headers=get_auth_header(UserRole.OPERATOR),
    )
    assert resp.status_code == 200
    frames = parse_sse_stream(resp.text)
    assert [f["event"] for f in frames] == ["node_transition", "hitl_paused"]
    assert frames[1]["data"]["payload"]["deal_size"] == "48000.00"


@pytest.mark.asyncio
async def test_workflow_events_follow_false_snapshot_on_running_workflow(
    isolated_db_and_events: list[str],
):
    """TC-SSE-008: Verify follow=false returns recorded events immediately for RUNNING workflows."""
    wf = await _create_workflow_session(status="RUNNING", current_node="crm_lookup")
    isolated_db_and_events.append(wf.task_id)

    writer = get_event_writer()
    await writer.write_event(
        WorkflowEvent(
            event_type=WorkflowEventType.NODE_START,
            task_id=wf.task_id,
            node="crm_lookup",
        )
    )

    resp = client.get(
        f"/api/v1/workflows/{wf.id}/events?follow=false",
        headers=get_auth_header(UserRole.VIEWER),
    )
    assert resp.status_code == 200
    frames = parse_sse_stream(resp.text)
    assert len(frames) == 1
    assert frames[0]["event"] == "node_start"


@pytest.mark.asyncio
async def test_workflow_polling_normalizes_complex_agent_state_snapshot(
    isolated_db_and_events: list[str],
):
    """TC-SSE-009: Verify GET /api/v1/workflows/{id} normalizes live AgentState snapshots cleanly."""
    snapshot = {
        "icp_score": 88.0,
        "lead_tier": "TIER_1_ENTERPRISE",
        "estimated_acv": "48000.00",
        "requires_hitl": True,
        "hitl_reasons": [
            "Estimated deal size ($48,000.00) exceeds $25,000.00 deterministic threshold",
            "Enterprise discount requested",
        ],
        "citations": [
            {
                "doc_id": "compliance:soc2_summary",
                "section": "scope",
                "citation_str": "[compliance:soc2_summary:scope]",
                "score": 0.94,
            },
            {
                "doc_id": "pricing:enterprise_rate_card",
                "section": "tier_3",
                "score": 0.91,
            },
        ],
        "node_history": [
            "intake_classify",
            "research_enrichment",
            "crm_lookup",
            "knowledge_retrieval",
            "lead_qualification",
            "response_generator",
            "policy_eval",
        ],
        "intent": "enterprise_inquiry",
        "sentiment": "POSITIVE",
        "urgency": "P2_HIGH",
        "assigned_ae_name": "Elena Vance",
    }
    wf = await _create_workflow_session(
        status="PAUSED_HITL",
        current_node="policy_eval",
        state_snapshot=snapshot,
    )
    isolated_db_and_events.append(wf.task_id)

    resp = client.get(
        f"/api/v1/workflows/{wf.id}",
        headers=get_auth_header(UserRole.VIEWER),
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["id"] == str(wf.id)
    assert data["state"] == "PAUSED_HITL"
    assert data["status"] == "PAUSED_HITL"
    assert data["lead_score"] == 88
    assert data["lead_tier"] == "TIER_1_ENTERPRISE"
    assert data["estimated_acv"] == "48000.00"
    assert data["requires_hitl"] is True
    assert "48,000.00" in data["hitl_reason"]
    assert len(data["hitl_reasons"]) == 2
    assert data["citations"] == [
        "[compliance:soc2_summary:scope]",
        "[pricing:enterprise_rate_card:tier_3]",
    ]
    assert data["node_history"] == snapshot["node_history"]
    assert data["intent"] == "enterprise_inquiry"
    assert data["assigned_ae_name"] == "Elena Vance"


@pytest.mark.asyncio
async def test_workflow_polling_and_sse_end_to_end_from_inbound_email(
    isolated_db_and_events: list[str],
):
    """TC-SSE-010: End-to-end F1+F19 flow from POST /inbound/email -> poll -> SSE events."""
    payload = {
        "message_id": "msg_e2e_techcorp_010",
        "sender": "david.chen@techcorp.com",
        "recipient": "sales@techopscorp.com",
        "subject": "Enterprise Platform Evaluation: SOC-2 & Okta SCIM",
        "body_text": (
            "Hi TechOps team,\n\n"
            "We are evaluating Nexora for our 800-seat engineering organization. "
            "Do you support SOC-2 Type II, Okta SCIM 2.0, and enterprise pricing?\n\n"
            "Best,\nDavid Chen\nVP of Technology, TechCorp"
        ),
    }

    ingest_resp = client.post(
        "/api/v1/inbound/email",
        json=payload,
        headers={"X-Trace-Id": "trace-e2e-p10-4"},
    )
    assert ingest_resp.status_code == 202
    ingest_data = ingest_resp.json()
    session_id = ingest_data["session_id"]
    poll_url = ingest_data["status_poll_url"]
    stream_url = ingest_data["telemetry_stream_url"]

    # Track task_id for cleanup
    async with get_sessionmaker()() as db_session:
        wf_obj = await db_session.get(WorkflowSession, uuid.UUID(session_id))
        assert wf_obj is not None
        isolated_db_and_events.append(wf_obj.task_id)

    # 1. Poll workflow status endpoint (F1)
    poll_resp = client.get(poll_url, headers=get_auth_header(UserRole.VIEWER))
    assert poll_resp.status_code == 200
    poll_data = poll_resp.json()
    assert poll_data["id"] == session_id
    assert poll_data["status"] in {"PAUSED_HITL", "COMPLETED"}
    assert poll_data["state"] == poll_data["status"]
    assert isinstance(poll_data["citations"], list)
    assert isinstance(poll_data["node_history"], list)
    assert "intake_classify" in poll_data["node_history"]

    # 2. Stream SSE telemetry events (F19)
    events_resp = client.get(stream_url, headers=get_auth_header(UserRole.VIEWER))
    assert events_resp.status_code == 200
    assert events_resp.headers["content-type"].startswith("text/event-stream")

    frames = parse_sse_stream(events_resp.text)
    assert len(frames) >= 2
    event_types = {f["event"] for f in frames}
    assert "node_start" in event_types
    assert "node_transition" in event_types
    # Verify PII masking across entire SSE stream
    assert "david.chen@techcorp.com" not in events_resp.text
