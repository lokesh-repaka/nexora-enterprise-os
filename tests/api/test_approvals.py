"""API integration tests for HITL Approval Queue endpoints (Phase 11 Task P11-1).

Proves F11, F12, F20:
- GET /api/v1/approvals & GET /api/v1/approvals/{id}: Pending queue & detail dossiers.
- POST /api/v1/approvals/{id}/approve, /reject, /modify: One-time human sign-off decisions.
- Strict RBAC: operator and admin permitted; viewer and sdr receive 403 Forbidden (F20).
- Anti-replay protection: Already-resolved items return 409 Conflict (F11).
- Monetary precision: Exact Decimal preservation (NUMERIC(12,2)) with zero float drift.
- Append-only audit trail: Every decision recorded in execution_audit_logs (N5).
"""

import uuid
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from backend.app.core.db import get_sessionmaker, init_db
from backend.app.core.security import UserRole, create_access_token
from backend.app.main import app
from backend.app.models.approval import HitlApprovalQueue
from backend.app.models.audit import ExecutionAuditLog
from backend.app.models.workflow import WorkflowSession


def get_auth_header(role: UserRole) -> dict[str, str]:
    """Generate signed Bearer auth header for a given RBAC role."""
    token = create_access_token(
        subject=f"test-{role.value}-id",
        email=f"{role.value}@techopscorp.com",
        role=role,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
async def isolated_approval_db():
    """Initialize DB and clean up test rows after every test for strict isolation."""
    await init_db()
    yield
    async with get_sessionmaker()() as session:
        await session.execute(delete(HitlApprovalQueue))
        await session.execute(delete(ExecutionAuditLog))
        await session.execute(delete(WorkflowSession))
        await session.commit()


async def _seed_approval_item(
    *,
    status: str = "PENDING",
    deal_value: Decimal = Decimal("48000.00"),
    with_workflow: bool = True,
    task_id: str | None = None,
) -> tuple[HitlApprovalQueue, WorkflowSession | None]:
    """Insert a HitlApprovalQueue item (and optional linked WorkflowSession) into DB."""
    item_id = uuid.uuid4()
    tid = task_id or f"task-hitl-{item_id.hex[:10]}"
    wf: WorkflowSession | None = None

    async with get_sessionmaker()() as session:
        if with_workflow:
            wf = WorkflowSession(
                id=uuid.uuid4(),
                task_id=tid,
                status="PAUSED_HITL",
                current_node="hitl_wait",
                state_snapshot={
                    "task_id": tid,
                    "requires_hitl": True,
                    "hitl_status": "PENDING",
                    "icp_score": 88.0,
                    "lead_tier": "TIER_1_ENTERPRISE",
                    "estimated_acv": str(deal_value),
                },
            )
            session.add(wf)
            await session.flush()

        item = HitlApprovalQueue(
            id=item_id,
            task_id=tid,
            workflow_session_id=wf.id if wf else None,
            deal_value_estimate=deal_value,
            trigger_reasons=[
                f"Estimated deal size (${deal_value:,.2f}) exceeds $25,000.00 deterministic threshold"
            ],
            proposed_draft_subject="Re: TechOps Corp Enterprise Tier & Security Controls",
            proposed_draft_body=(
                "Hi David,\n\n"
                "TechOps Corp maintains SOC-2 Type II compliance [compliance:soc2_summary:scope] "
                "and supports Okta SCIM 2.0 on our Enterprise Tier [pricing:enterprise_rate_card:tier_3].\n\n"
                "Best,\nTechOps Corp Enterprise Team"
            ),
            cited_sources=[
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
            ],
            status=status,
        )
        session.add(item)
        await session.commit()
        await session.refresh(item)
        if wf is not None:
            await session.refresh(wf)
        return item, wf


@pytest.mark.asyncio
async def test_approvals_unauthenticated_returns_401():
    """TC-HITL-001: Verify all approval endpoints reject unauthenticated requests with 401."""
    item, _ = await _seed_approval_item()

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        assert (await ac.get("/api/v1/approvals")).status_code == 401
        assert (await ac.get(f"/api/v1/approvals/{item.id}")).status_code == 401
        assert (
            await ac.post(f"/api/v1/approvals/{item.id}/approve", json={})
        ).status_code == 401
        assert (
            await ac.post(f"/api/v1/approvals/{item.id}/reject", json={"reason": "No"})
        ).status_code == 401
        assert (
            await ac.post(
                f"/api/v1/approvals/{item.id}/modify",
                json={"revised_draft_text": "Edited"},
            )
        ).status_code == 401


@pytest.mark.asyncio
async def test_approvals_rbac_denies_viewer_and_sdr_with_403():
    """TC-HITL-002: Proves F20 — viewer and sdr roles receive 403 Forbidden on all HITL routes."""
    item, _ = await _seed_approval_item()

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        for forbidden_role in [UserRole.VIEWER, UserRole.SDR]:
            headers = get_auth_header(forbidden_role)
            assert (
                await ac.get("/api/v1/approvals", headers=headers)
            ).status_code == 403
            assert (
                await ac.get(f"/api/v1/approvals/{item.id}", headers=headers)
            ).status_code == 403
            assert (
                await ac.post(
                    f"/api/v1/approvals/{item.id}/approve",
                    json={"notes": "Attempted bypass"},
                    headers=headers,
                )
            ).status_code == 403
            assert (
                await ac.post(
                    f"/api/v1/approvals/{item.id}/reject",
                    json={"reason": "Attempted bypass"},
                    headers=headers,
                )
            ).status_code == 403
            assert (
                await ac.post(
                    f"/api/v1/approvals/{item.id}/modify",
                    json={"revised_draft_text": "Attempted bypass"},
                    headers=headers,
                )
            ).status_code == 403


@pytest.mark.asyncio
async def test_approvals_list_queue_operator_and_admin_pagination_and_filtering():
    """TC-HITL-003: Verify operator/admin queue listing, default PENDING filter, and pagination."""
    pending1, _ = await _seed_approval_item(
        status="PENDING", deal_value=Decimal("48000.00")
    )
    pending2, _ = await _seed_approval_item(
        status="PENDING", deal_value=Decimal("72500.50")
    )
    await _seed_approval_item(status="APPROVED", deal_value=Decimal("30000.00"))

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        # Default listing returns only PENDING items for both operator and admin
        for role in [UserRole.OPERATOR, UserRole.ADMIN]:
            resp = await ac.get("/api/v1/approvals", headers=get_auth_header(role))
            assert resp.status_code == 200
            data = resp.json()
            assert data["total"] == 2
            assert len(data["items"]) == 2
            assert {item["id"] for item in data["items"]} == {
                str(pending1.id),
                str(pending2.id),
            }

        # Pagination page=1&size=1
        resp_page = await ac.get(
            "/api/v1/approvals?page=1&size=1",
            headers=get_auth_header(UserRole.OPERATOR),
        )
        assert resp_page.status_code == 200
        page_data = resp_page.json()
        assert page_data["total"] == 2
        assert page_data["pages"] == 2
        assert len(page_data["items"]) == 1

        # Explicit status=ALL returns all 3 items
        resp_all = await ac.get(
            "/api/v1/approvals?status=ALL",
            headers=get_auth_header(UserRole.ADMIN),
        )
        assert resp_all.status_code == 200
        assert resp_all.json()["total"] == 3

        # Explicit status=APPROVED returns 1 item
        resp_approved = await ac.get(
            "/api/v1/approvals?status=APPROVED",
            headers=get_auth_header(UserRole.OPERATOR),
        )
        assert resp_approved.status_code == 200
        assert resp_approved.json()["total"] == 1


@pytest.mark.asyncio
async def test_get_approval_by_id_returns_detail_and_404_when_missing():
    """TC-HITL-004: Verify single approval detail dossier and 404 on unknown UUID."""
    item, _ = await _seed_approval_item(deal_value=Decimal("48000.00"))
    headers = get_auth_header(UserRole.OPERATOR)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get(f"/api/v1/approvals/{item.id}", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == str(item.id)
        assert data["task_id"] == item.task_id
        assert data["status"] == "PENDING"
        assert Decimal(str(data["deal_value_estimate"])) == Decimal("48000.00")
        assert len(data["cited_sources"]) == 2

        missing_id = uuid.uuid4()
        resp_404 = await ac.get(f"/api/v1/approvals/{missing_id}", headers=headers)
        assert resp_404.status_code == 404


@pytest.mark.asyncio
async def test_approve_item_transitions_status_resumes_workflow_and_audits():
    """TC-HITL-005: Verify POST /approve transitions status, updates workflow, and writes audit log."""
    item, wf = await _seed_approval_item(deal_value=Decimal("48000.00"))
    assert wf is not None

    headers = get_auth_header(UserRole.OPERATOR)
    headers["X-Trace-Id"] = "trace-hitl-approve-005"

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.post(
            f"/api/v1/approvals/{item.id}/approve",
            json={
                "notes": "Approved enterprise pricing with standard Tier 1 commitment."
            },
            headers=headers,
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == str(item.id)
    assert data["status"] == "APPROVED"
    assert data["task_id"] == item.task_id
    assert data["actor"] == "operator@techopscorp.com"
    assert data["resumed"] is True
    assert "Tier 1" in (data["notes"] or "")

    # Verify DB persistence on approval item, workflow session, and append-only audit log
    async with get_sessionmaker()() as session:
        updated_item = await session.get(HitlApprovalQueue, item.id)
        assert updated_item is not None
        assert updated_item.status == "APPROVED"
        assert updated_item.assigned_operator_id == "operator@techopscorp.com"
        assert updated_item.reviewed_at is not None

        updated_wf = await session.get(WorkflowSession, wf.id)
        assert updated_wf is not None
        assert updated_wf.state_snapshot.get("hitl_status") == "APPROVED"
        assert (
            updated_wf.state_snapshot.get("human_reviewer_id")
            == "operator@techopscorp.com"
        )

        audit_stmt = select(ExecutionAuditLog).where(
            ExecutionAuditLog.task_id == item.task_id,
            ExecutionAuditLog.node_name == "hitl_approval_api",
        )
        audit_rows = (await session.execute(audit_stmt)).scalars().all()
        assert len(audit_rows) == 1
        assert audit_rows[0].output_payload is not None
        assert audit_rows[0].output_payload["decision"] == "APPROVED"


@pytest.mark.asyncio
async def test_approve_anti_replay_returns_409_conflict():
    """TC-HITL-006: Proves F11 anti-replay — resolved items reject any second decision with 409."""
    item, _ = await _seed_approval_item()
    headers = get_auth_header(UserRole.OPERATOR)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        # Also verifies empty body works cleanly on /approve
        first = await ac.post(
            f"/api/v1/approvals/{item.id}/approve",
            headers=headers,
        )
        assert first.status_code == 200

        # Replay attempts across all three decision endpoints must return 409 Conflict
        assert (
            await ac.post(
                f"/api/v1/approvals/{item.id}/approve",
                json={"notes": "Replay approve"},
                headers=headers,
            )
        ).status_code == 409
        assert (
            await ac.post(
                f"/api/v1/approvals/{item.id}/reject",
                json={"reason": "Replay reject"},
                headers=headers,
            )
        ).status_code == 409
        assert (
            await ac.post(
                f"/api/v1/approvals/{item.id}/modify",
                json={"revised_draft_text": "Replay modify"},
                headers=headers,
            )
        ).status_code == 409


@pytest.mark.asyncio
async def test_decision_endpoints_nonexistent_return_404():
    """TC-HITL-007: Verify approve/reject/modify return 404 for nonexistent approval UUID."""
    missing_id = uuid.uuid4()
    headers = get_auth_header(UserRole.ADMIN)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        assert (
            await ac.post(
                f"/api/v1/approvals/{missing_id}/approve", json={}, headers=headers
            )
        ).status_code == 404
        assert (
            await ac.post(
                f"/api/v1/approvals/{missing_id}/reject",
                json={"reason": "Unknown"},
                headers=headers,
            )
        ).status_code == 404
        assert (
            await ac.post(
                f"/api/v1/approvals/{missing_id}/modify",
                json={"revised_draft_text": "Updated"},
                headers=headers,
            )
        ).status_code == 404


@pytest.mark.asyncio
async def test_reject_item_halts_workflow_and_persists_reason():
    """TC-HITL-008: Verify POST /reject transitions status to REJECTED and halts workflow."""
    item, wf = await _seed_approval_item()
    assert wf is not None
    headers = get_auth_header(UserRole.ADMIN)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        # Empty reason rejected with 422
        bad_resp = await ac.post(
            f"/api/v1/approvals/{item.id}/reject",
            json={"reason": "   "},
            headers=headers,
        )
        assert bad_resp.status_code == 422

        resp = await ac.post(
            f"/api/v1/approvals/{item.id}/reject",
            json={"reason": "Competitor domain identified."},
            headers=headers,
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "REJECTED"
    assert data["task_id"] == item.task_id
    assert data["actor"] == "admin@techopscorp.com"
    assert data["resumed"] is False

    async with get_sessionmaker()() as session:
        updated_wf = await session.get(WorkflowSession, wf.id)
        assert updated_wf is not None
        assert updated_wf.status == "REJECTED"
        assert updated_wf.state_snapshot.get("hitl_status") == "REJECTED"


@pytest.mark.asyncio
async def test_modify_item_updates_draft_and_resumes_with_human_override():
    """TC-HITL-009: Proves F12 — POST /modify saves human override draft and resumes workflow."""
    item, wf = await _seed_approval_item()
    assert wf is not None
    headers = get_auth_header(UserRole.OPERATOR)

    revised_body = (
        "Hi David,\n\nCustom executive proposal approved by Sales Director "
        "with 30-day onboarding SLA [compliance:soc2_summary:scope].\n\nBest,\nElena"
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        # Empty revised_draft_text rejected with 422
        bad_resp = await ac.post(
            f"/api/v1/approvals/{item.id}/modify",
            json={"revised_draft_text": "   "},
            headers=headers,
        )
        assert bad_resp.status_code == 422

        resp = await ac.post(
            f"/api/v1/approvals/{item.id}/modify",
            json={
                "revised_draft_text": revised_body,
                "revised_draft_subject": "Re: Executive Enterprise Proposal — TechOps Corp",
                "notes": "Adjusted implementation SLA to 30 days.",
            },
            headers=headers,
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "MODIFIED"
    assert data["task_id"] == item.task_id
    assert data["actor"] == "operator@techopscorp.com"
    assert data["resumed"] is True

    async with get_sessionmaker()() as session:
        updated_item = await session.get(HitlApprovalQueue, item.id)
        assert updated_item is not None
        assert updated_item.status == "MODIFIED"
        assert updated_item.proposed_draft_body == revised_body
        assert (
            updated_item.proposed_draft_subject
            == "Re: Executive Enterprise Proposal — TechOps Corp"
        )

        updated_wf = await session.get(WorkflowSession, wf.id)
        assert updated_wf is not None
        assert updated_wf.state_snapshot.get("human_edited_draft") == revised_body
        assert updated_wf.state_snapshot.get("hitl_status") == "MODIFIED"


@pytest.mark.asyncio
async def test_approvals_canonical_decimal_precision():
    """TC-HITL-010: Verify exact Decimal monetary precision (NUMERIC(12,2)) with zero float drift."""
    precise_acv = Decimal("48999.95")
    item, _ = await _seed_approval_item(deal_value=precise_acv, with_workflow=False)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get(
            f"/api/v1/approvals/{item.id}",
            headers=get_auth_header(UserRole.OPERATOR),
        )
    assert resp.status_code == 200
    assert Decimal(str(resp.json()["deal_value_estimate"])) == precise_acv
    assert str(resp.json()["deal_value_estimate"]) == "48999.95"
