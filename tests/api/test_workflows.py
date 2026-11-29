"""API integration tests for Workflow session browse endpoints (Phase 4 Task P4-3)."""

import uuid

import pytest
from fastapi.testclient import TestClient

from backend.app.core.db import get_sessionmaker, init_db
from backend.app.core.security import UserRole, create_access_token
from backend.app.main import app
from backend.app.models.workflow import InboundInquiry, WorkflowSession

client = TestClient(app)


@pytest.fixture(autouse=True)
async def seed_workflow_data():
    """Ensure database schema is initialized and seeded with sample workflow sessions."""
    await init_db()
    async with get_sessionmaker()() as session:
        # Check if already seeded to ensure idempotency across test functions
        existing = await session.get(
            WorkflowSession, uuid.UUID("3fa85f64-5717-4562-b3fc-2c963f66afa6")
        )
        if existing:
            return

        # Create a paused HITL workflow session with state snapshot and linked inquiry
        wf_hitl = WorkflowSession(
            id=uuid.UUID("3fa85f64-5717-4562-b3fc-2c963f66afa6"),
            task_id="task-workflow-hitl-001",
            status="PAUSED_HITL",
            current_node="hitl_gate",
            checkpoint_id="chk_hitl_001",
            state_snapshot={
                "lead_score": 88,
                "lead_tier": "TIER_1_ENTERPRISE",
                "estimated_acv": "48000.00",
                "requires_hitl": True,
                "hitl_reason": "Estimated deal size ($48,000.00) exceeds $25,000.00 deterministic threshold",
                "citations": [
                    "[compliance:soc2_summary:scope]",
                    "[pricing:enterprise_rate_card:tier_1]",
                ],
            },
        )
        session.add(wf_hitl)

        inquiry = InboundInquiry(
            id=uuid.UUID("1fa85f64-5717-4562-b3fc-2c963f66afa1"),
            task_id="task-inquiry-hitl-001",
            workflow_session_id=wf_hitl.id,
            sender_email="david.chen@techcorp.com",
            sender_name="David Chen",
            subject="Inquiry: Enterprise Tier & Security Controls",
            body_plain="We are evaluating your Autonomous Operations Agent.",
            intent="ENTERPRISE_INQUIRY",
            sentiment="PROFESSIONAL",
            urgency="MEDIUM",
            icp_score=88,
            status="PAUSED_HITL",
        )
        session.add(inquiry)

        # Create additional sessions with different statuses for pagination and filtering tests
        for i in range(1, 15):
            wf = WorkflowSession(
                id=uuid.uuid4(),
                task_id=f"task-workflow-running-{i:03d}",
                status="RUNNING" if i % 2 == 0 else "COMPLETED",
                current_node="classify_triage" if i % 2 == 0 else "audit_close",
                checkpoint_id=f"chk_{i:03d}",
                state_snapshot={"step": i},
            )
            session.add(wf)

        await session.commit()


def get_auth_header(role: UserRole = UserRole.VIEWER) -> dict[str, str]:
    token = create_access_token(
        subject="test-user-id",
        email=f"{role.value}@techopscorp.com",
        role=role,
    )
    return {"Authorization": f"Bearer {token}"}


def test_workflows_unauthenticated_returns_401():
    """Verify workflow endpoints enforce authentication."""
    resp = client.get("/api/v1/workflows")
    assert resp.status_code == 401


def test_workflows_accessible_by_all_roles():
    """Verify viewer, sdr, operator, and admin can all browse workflow sessions."""
    for role in [UserRole.VIEWER, UserRole.SDR, UserRole.OPERATOR, UserRole.ADMIN]:
        resp = client.get("/api/v1/workflows", headers=get_auth_header(role))
        assert resp.status_code == 200, f"Role {role} failed with {resp.status_code}"


def test_list_workflows_pagination_and_structure():
    """Verify pagination metadata and workflow summary fields."""
    headers = get_auth_header(UserRole.VIEWER)
    resp = client.get("/api/v1/workflows?page=1&size=5", headers=headers)
    assert resp.status_code == 200
    data = resp.json()

    assert data["total"] == 15  # 1 hitl + 14 generated
    assert data["page"] == 1
    assert data["size"] == 5
    assert data["pages"] == 3
    assert len(data["items"]) == 5

    first = data["items"][0]
    assert "id" in first
    assert "task_id" in first
    assert "status" in first
    assert "state" in first
    assert "current_node" in first
    assert "created_at" in first
    assert "updated_at" in first


def test_list_workflows_filtering_by_status():
    """Verify filtering workflow sessions by lifecycle status."""
    headers = get_auth_header(UserRole.VIEWER)

    # Filter for PAUSED_HITL
    resp = client.get("/api/v1/workflows?status=PAUSED_HITL", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["status"] == "PAUSED_HITL"
    assert data["items"][0]["task_id"] == "task-workflow-hitl-001"

    # Filter for COMPLETED
    resp_completed = client.get("/api/v1/workflows?status=COMPLETED", headers=headers)
    assert resp_completed.status_code == 200
    data_completed = resp_completed.json()
    assert data_completed["total"] == 7
    for item in data_completed["items"]:
        assert item["status"] == "COMPLETED"


def test_get_workflow_by_id_returns_detail():
    """Verify GET /api/v1/workflows/{id} returns full state matching API contract."""
    headers = get_auth_header(UserRole.VIEWER)
    target_id = "3fa85f64-5717-4562-b3fc-2c963f66afa6"

    resp = client.get(f"/api/v1/workflows/{target_id}", headers=headers)
    assert resp.status_code == 200
    data = resp.json()

    assert data["id"] == target_id
    assert data["inquiry_id"] == "1fa85f64-5717-4562-b3fc-2c963f66afa1"
    assert data["state"] == "PAUSED_HITL"
    assert data["status"] == "PAUSED_HITL"
    assert data["lead_score"] == 88
    assert data["lead_tier"] == "TIER_1_ENTERPRISE"
    assert str(data["estimated_acv"]) == "48000.00"
    assert data["requires_hitl"] is True
    assert (
        data["hitl_reason"]
        == "Estimated deal size ($48,000.00) exceeds $25,000.00 deterministic threshold"
    )
    assert data["citations"] == [
        "[compliance:soc2_summary:scope]",
        "[pricing:enterprise_rate_card:tier_1]",
    ]
    assert data["current_node"] == "hitl_gate"
    assert "created_at" in data
    assert "updated_at" in data


def test_get_nonexistent_workflow_returns_404():
    """Verify non-existent workflow session ID returns 404."""
    headers = get_auth_header(UserRole.VIEWER)
    random_id = str(uuid.uuid4())
    resp = client.get(f"/api/v1/workflows/{random_id}", headers=headers)
    assert resp.status_code == 404
    assert f"'{random_id}' not found" in resp.json()["detail"]
