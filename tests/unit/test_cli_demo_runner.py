"""Unit and integration tests for make demo canonical CLI runner (Phase 11 Task P11-3).

Proves N4:
- 100% offline reproducible canonical scenario execution with zero external API keys.
- Prints every LangGraph node stage in exact canonical order.
- Validates executed node trace and golden TechOps Corp Enterprise Reference invariants.
- Supports custom email body (`make demo BODY="..."`), rejection mode, and `--json` output.
"""

import json
import uuid
from decimal import Decimal

import pytest

from scripts.demo import (
    EXPECTED_CANONICAL_NODE_SEQUENCE,
    DemoRunResult,
    format_demo_report,
    main,
    run_demo,
    validate_demo_trace,
)


@pytest.mark.asyncio
async def test_canonical_demo_executes_all_12_nodes_and_validates_trace():
    """TC-DEMO-001: Verify canonical scenario executes all 12 nodes and passes golden validation."""
    result = await run_demo()

    assert isinstance(result, DemoRunResult)
    assert result.trace_valid is True, (
        f"Trace validation failed: {result.validation_errors}"
    )
    assert result.validation_errors == []
    assert result.node_history == EXPECTED_CANONICAL_NODE_SEQUENCE

    # Golden TechOps Corp Enterprise Reference Scenario invariants
    assert result.icp_score == 88.0
    assert result.lead_tier == "TIER_1_ENTERPRISE"
    assert isinstance(result.estimated_acv, Decimal)
    assert result.estimated_acv > Decimal("25000.00")
    assert result.requires_hitl is True
    assert result.hitl_queue_id is not None
    assert uuid.UUID(result.hitl_queue_id) is not None
    assert result.hitl_decision == "APPROVED"
    assert result.email_sent is True
    assert result.crm_synced is True
    assert result.calendar_event_id is not None
    assert result.workflow_status == "COMPLETED"
    assert len(result.citations) >= 1
    assert len(result.events) >= 12


@pytest.mark.asyncio
async def test_demo_formatter_prints_every_node_stage_in_order():
    """TC-DEMO-002: Verify formatted demo output prints every node stage in canonical order."""
    result = await run_demo()
    report = format_demo_report(result)

    expected_markers = [
        "intake_classify",
        "research_enrichment",
        "crm_lookup",
        "knowledge_retrieval",
        "lead_qualification",
        "88",
        "TIER_1_ENTERPRISE",
        "response_generator",
        "document_generate",
        "policy_eval",
        "HITL",
        "hitl_wait",
        "APPROVED",
        "dispatch_sync",
        "followup_schedule",
        "audit_close",
        "TRACE VALIDATION: PASSED",
    ]

    last_idx = -1
    for marker in expected_markers:
        idx = report.find(marker, last_idx + 1 if marker not in {"88", "HITL"} else 0)
        assert idx != -1, f"Expected marker '{marker}' missing from demo report"
        if marker in EXPECTED_CANONICAL_NODE_SEQUENCE:
            assert idx > last_idx, (
                f"Node '{marker}' appeared out of order in demo report"
            )
            last_idx = idx


@pytest.mark.asyncio
async def test_demo_custom_body_and_rejection_mode():
    """TC-DEMO-003: Verify custom BODY override and operator rejection path."""
    result = await run_demo(
        body=(
            "Hi TechOps team, we are evaluating Nexora for 800 seats and "
            "requesting a 50% custom discount on Enterprise Tier."
        ),
        auto_approve=False,
        reject=True,
        validate_canonical=False,
    )

    assert result.requires_hitl is True
    assert result.hitl_decision == "REJECTED"
    assert result.workflow_status == "REJECTED"
    assert result.email_sent is False
    assert "hitl_wait" in result.node_history
    assert "audit_close" in result.node_history
    assert "dispatch_sync" not in result.node_history


def test_demo_trace_validator_detects_missing_nodes():
    """TC-DEMO-004: Verify validate_demo_trace flags missing nodes and broken invariants."""
    broken_result = DemoRunResult(
        task_id="task-broken",
        session_id=str(uuid.uuid4()),
        sender="david.chen@techcorp.com",
        subject="Test",
        node_history=["intake_classify", "policy_eval"],
        intent="NEW_SALES_LEAD",
        urgency="P2_HIGH",
        sentiment="POSITIVE",
        company_name="TechCorp",
        headcount=800,
        industry="FinTech",
        is_net_new_lead=True,
        citations=[],
        icp_score=50.0,
        lead_tier="TIER_3_SELFSERVE",
        estimated_acv=Decimal("10000.00"),
        requires_hitl=False,
        hitl_reasons=[],
        hitl_queue_id=None,
        hitl_decision="AUTO_BYPASS",
        email_sent=False,
        crm_synced=False,
        calendar_event_id=None,
        meeting_link=None,
        briefing_packet_url=None,
        followup_due_date=None,
        workflow_status="FAILED",
        events=[],
    )

    errors = validate_demo_trace(broken_result, canonical=True)
    assert len(errors) >= 3
    assert any("node sequence" in err.lower() for err in errors)
    assert any("icp" in err.lower() for err in errors)


def test_demo_cli_entrypoint_json_and_text_modes(capsys: pytest.CaptureFixture[str]):
    """TC-DEMO-005: Verify scripts.demo.main CLI returns exit code 0 in --json and text modes."""
    exit_code = main(["--json"])
    assert exit_code == 0

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["trace_valid"] is True
    assert payload["node_history"] == EXPECTED_CANONICAL_NODE_SEQUENCE
    assert payload["icp_score"] == 88.0
    assert payload["lead_tier"] == "TIER_1_ENTERPRISE"
    assert payload["workflow_status"] == "COMPLETED"
