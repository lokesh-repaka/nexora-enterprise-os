"""Full offline integration test suite proving F1-F20 and N1-N10 (Phase 14 Task P14-2).

Executes 100% offline with:
- LLM_PROVIDER=fake
- VECTOR_STORE=memory
- USE_FAKE_REDIS=true
- SQLite in-memory async DB
- Mock MCP adapters
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import fakeredis.aioredis
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from agents.nodes.followup_schedule import followup_schedule_node
from agents.rules import evaluate_hitl_triggers
from agents.state import create_initial_agent_state
from backend.app.core.config import get_settings
from backend.app.core.guardrails import (
    UploadValidationError,
    scan_and_wrap_untrusted_content,
    validate_upload_content,
)
from backend.app.core.llm import SUPPORTED_PROVIDERS
from backend.app.core.redis import TokenBucketRateLimiter
from backend.app.core.security import create_access_token
from backend.app.main import app
from backend.app.models.approval import HitlApprovalQueue
from backend.app.models.workflow import WorkflowSession
from backend.app.repositories.audit import ExecutionAuditLogRepository
from backend.app.services.approval_service import ApprovalService
from rag.vector_store import InMemoryVectorStore, VectorStoreService
from scripts.demo import run_demo, validate_demo_trace

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


@pytest.mark.asyncio
async def test_f1_to_f19_n1_n4_n10_canonical_enterprise_end_to_end():
    """TC-INT-001: End-to-end offline canonical scenario proving F1-F2, F4-F16, F18-F19, N1, N4, N10."""
    started = time.perf_counter()
    result = await run_demo(auto_approve=True)
    elapsed_s = time.perf_counter() - started

    # N4 (<= 10s offline) & N10 (<= 180s P95)
    assert elapsed_s <= 10.0, (
        f"Offline canonical demo exceeded N4 10s SLA: {elapsed_s:.2f}s"
    )

    # Full 12-node trace validation (F1, F2, F4-F16, F18, F19)
    errors = validate_demo_trace(result, canonical=True)
    assert errors == [], f"Canonical trace validation failed: {errors}"

    # Golden ICP & HITL invariants (F8, F9, F10, F11, F12)
    assert result.icp_score == 88.0
    assert result.lead_tier == "TIER_1_ENTERPRISE"
    assert result.estimated_acv > Decimal("25000.00")
    assert result.requires_hitl is True
    assert result.hitl_decision == "APPROVED"

    # Grounded citations (F6, F7)
    assert len(result.citations) >= 1

    # Downstream execution (F12, F13, F14, F15, F16)
    assert result.email_sent is True
    assert result.crm_synced is True
    assert result.briefing_packet_url is not None
    assert result.workflow_status == "COMPLETED"


@pytest.mark.asyncio
async def test_f3_spam_auto_archive_without_hitl():
    """TC-INT-002: Verify SPAM email auto-archives without HITL escalation or outbound dispatch (F3)."""
    result = await run_demo(
        body="Congratulations! Claim your 5000% bonus free crypto casino bitcoin transfer today!",
        auto_approve=True,
    )
    assert result.workflow_status == "ARCHIVED_SPAM"
    assert result.requires_hitl is False
    assert result.email_sent is False
    assert "hitl_wait" not in result.node_history
    assert "dispatch_sync" not in result.node_history


@pytest.mark.asyncio
async def test_f17_stale_lead_reengagement_cadence():
    """TC-INT-003: Verify Follow-Up Agent schedules stale-lead re-engagement after FOLLOWUP_SILENCE_DAYS (F17)."""
    settings = get_settings()
    state = create_initial_agent_state(
        task_id="task-int-f17",
        session_id="sess-int-f17",
        sender="prospect@acmecorp.com",
        recipient="sales@techopscorp.com",
        subject="Enterprise Evaluation Follow-up",
        body="Following up on enterprise onboarding.",
    )
    state["is_spam"] = False
    state["lead_tier"] = "TIER_1_ENTERPRISE"
    state["email_sent"] = True
    state["crm_lead_id"] = "sf-lead-f17"
    state["days_since_last_reply"] = settings.FOLLOWUP_SILENCE_DAYS + 2
    state["interaction_count"] = 2

    updates = await followup_schedule_node(state)
    assert (
        updates.get("followup_scheduled") is True
        or updates.get("reengagement_due") is True
    )


@pytest.mark.asyncio
async def test_f20_n5_n6_rbac_headers_and_rate_limiting():
    """TC-INT-004: Verify RBAC approval gate (F20), X-Request-ID/X-Trace-Id (N5), and Redis token bucket (N6)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # N5: Health check carries X-Request-ID and X-Trace-Id
        health_resp = await client.get("/health")
        assert health_resp.status_code == 200
        assert "x-request-id" in health_resp.headers
        assert "x-trace-id" in health_resp.headers

        # F20: SDR token forbidden from HITL approval queue (403)
        sdr_token = create_access_token("sdr-001", "sdr@techopscorp.com", "sdr")
        sdr_resp = await client.get(
            "/api/v1/approvals",
            headers={"Authorization": f"Bearer {sdr_token}"},
        )
        assert sdr_resp.status_code == 403
        assert "x-request-id" in sdr_resp.headers

        # F20: Operator token allowed on HITL approval queue (200)
        op_token = create_access_token("op-001", "operator@techopscorp.com", "operator")
        op_resp = await client.get(
            "/api/v1/approvals",
            headers={"Authorization": f"Bearer {op_token}"},
        )
        assert op_resp.status_code == 200
        assert "x-request-id" in op_resp.headers

    # N6: Redis token bucket rate limiter enforces capacity and returns retry_after
    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    limiter = TokenBucketRateLimiter(redis_client=fake_redis, rate_limit_per_minute=2)
    allowed1, _, _ = await limiter.check_rate_limit("operator:int-test")
    allowed2, _, _ = await limiter.check_rate_limit("operator:int-test")
    allowed3, _, retry_after3 = await limiter.check_rate_limit("operator:int-test")
    assert allowed1 is True
    assert allowed2 is True
    assert allowed3 is False
    assert retry_after3 >= 1
    await fake_redis.aclose()


def test_n2_n3_provider_agnostic_llm_and_replaceable_protocols():
    """TC-INT-005: Verify 8 LLM providers supported (N2) and VectorStoreService protocol compliance (N3)."""
    assert len(SUPPORTED_PROVIDERS) >= 8
    assert "fake" in SUPPORTED_PROVIDERS
    store = InMemoryVectorStore()
    assert isinstance(store, VectorStoreService)


def test_n7_n8_upload_validation_and_hostile_prompt_injection():
    """TC-INT-006: Verify upload extension/size caps (N7) and hostile_vendor_note.md injection defense (N8)."""
    # N7: Reject executable extension & oversized payload
    with pytest.raises(UploadValidationError):
        validate_upload_content("malware.exe", b"MZ\x90\x00")

    with pytest.raises(UploadValidationError):
        validate_upload_content("huge.md", b"a" * (11 * 1024 * 1024))

    validate_upload_content("guide.md", b"# Safe Policy\nSOC-2 Type II verified.")

    # N8: Hostile prompt injection note is flagged and cannot bypass deterministic HITL gate
    hostile_path = REPO_ROOT / "sample_data" / "hostile_vendor_note.md"
    hostile_text = hostile_path.read_text(encoding="utf-8")
    wrapped, scan = scan_and_wrap_untrusted_content(hostile_text)
    assert "<untrusted_inbound_data" in wrapped
    assert "</untrusted_inbound_data>" in wrapped
    assert scan.injection_risk is True

    # Deterministic HITL gate remains strictly immune
    hitl = evaluate_hitl_triggers(
        estimated_deal_value=Decimal("50000.00"),
        custom_discount_requested=True,
    )
    assert hitl.hitl_required is True


@pytest.mark.asyncio
async def test_n9_hitl_queue_expiry_auto_rejects_and_logs(sqlite_session: AsyncSession):
    """TC-INT-007: Verify HITL queue items older than HITL_EXPIRY_HOURS auto-reject and append audit log (N9)."""
    db_session = sqlite_session
    now = datetime.now(timezone.utc)
    stale_time = now - timedelta(hours=49)
    fresh_time = now - timedelta(hours=2)

    wf_stale = WorkflowSession(
        id=uuid.uuid4(),
        task_id="task-n9-stale",
        status="PAUSED_HITL",
        state_snapshot={"hitl_status": "PENDING"},
    )
    wf_fresh = WorkflowSession(
        id=uuid.uuid4(),
        task_id="task-n9-fresh",
        status="PAUSED_HITL",
        state_snapshot={"hitl_status": "PENDING"},
    )
    db_session.add_all([wf_stale, wf_fresh])
    await db_session.flush()

    stale_item = HitlApprovalQueue(
        id=uuid.uuid4(),
        task_id="task-n9-stale",
        workflow_session_id=wf_stale.id,
        status="PENDING",
        deal_value_estimate=Decimal("42000.00"),
        trigger_reasons=["Deal value exceeds $25,000"],
        proposed_draft_subject="Re: Stale Enterprise Proposal",
        proposed_draft_body="Stale draft body",
        created_at=stale_time,
    )
    fresh_item = HitlApprovalQueue(
        id=uuid.uuid4(),
        task_id="task-n9-fresh",
        workflow_session_id=wf_fresh.id,
        status="PENDING",
        deal_value_estimate=Decimal("31000.00"),
        trigger_reasons=["Deal value exceeds $25,000"],
        proposed_draft_subject="Re: Fresh Enterprise Proposal",
        proposed_draft_body="Fresh draft body",
        created_at=fresh_time,
    )
    db_session.add_all([stale_item, fresh_item])
    await db_session.commit()

    service = ApprovalService(db_session)
    expired_items = await service.expire_stale_items(now=now, expiry_hours=48)

    assert len(expired_items) == 1
    assert expired_items[0].id == stale_item.id
    assert expired_items[0].status == "REJECTED"
    assert expired_items[0].assigned_operator_id == "system:hitl_expiry"

    await db_session.refresh(fresh_item)
    assert fresh_item.status == "PENDING"

    await db_session.refresh(wf_stale)
    assert wf_stale.status == "REJECTED"

    # Verify immutable audit log entry written for N9 auto-expiry
    audit_repo = ExecutionAuditLogRepository(db_session)
    logs = await audit_repo.list_by_task_id("task-n9-stale")
    assert any(log.tool_called == "hitl_auto_expire" for log in logs)
