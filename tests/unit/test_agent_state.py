"""Unit tests for AgentState schema and FakeChatModel structured output support (P9-1).

Proves N1 (Runs offline without network/API keys) and N2 (Provider-agnostic AI with structured output).
"""

from decimal import Decimal

import pytest
from langchain_core.messages import HumanMessage

from agents.state import (
    AuditCloseOutput,
    CrmLookupOutput,
    DispatchSyncOutput,
    DocumentGenerateOutput,
    FollowupScheduleOutput,
    IntakeClassifyOutput,
    KnowledgeRetrievalOutput,
    LeadQualificationOutput,
    PolicyEvalOutput,
    ResearchEnrichmentOutput,
    ResponseGeneratorOutput,
    create_initial_agent_state,
)
from backend.app.core.llm import FakeChatModel, get_llm


def test_agent_state_initialization_and_canonical_fields():
    """Verify create_initial_agent_state populates all canonical fields with safe defaults."""
    state = create_initial_agent_state(
        task_id="task-test-001",
        session_id="sess-test-001",
        sender="alice@techcorp.com",
        recipient="sales@techopscorp.com",
        subject="Enterprise SOC-2 and Pricing Inquiry",
        body="Hi, we are an 800-seat team looking for your SOC-2 report and Okta SCIM pricing.",
    )

    assert isinstance(state, dict)
    assert state["task_id"] == "task-test-001"
    assert state["session_id"] == "sess-test-001"
    assert state["workflow_status"] == "PENDING"
    assert state["current_node"] is None
    assert state["node_history"] == []
    assert state["errors"] == []
    assert state["messages"] == []

    # Inbound email fields
    assert state["inbound_email"]["sender"] == "alice@techcorp.com"
    assert state["inbound_email"]["subject"] == "Enterprise SOC-2 and Pricing Inquiry"
    assert state["sender_domain"] == "techcorp.com"
    assert state["is_spam"] is False

    # Qualification & HITL default safe invariants
    assert state["icp_score"] == 0.0
    assert state["lead_tier"] == "UNQUALIFIED"
    assert state["requires_hitl"] is False
    assert state["hitl_reasons"] == []
    assert state["citations"] == []
    assert state["knowledge_gap"] is False


def test_agent_state_partial_updates_and_history_accumulation():
    """Verify partial dictionary updates accumulate node transitions and history."""
    state = create_initial_agent_state(
        task_id="task-test-002",
        session_id="sess-test-002",
        sender="bob@midmarket.com",
        recipient="sales@techopscorp.com",
        subject="Demo Request",
        body="Can we schedule a demo?",
    )

    # Node 1: intake_classify
    intake_update = {
        "intent": "MEETING_REQUEST",
        "urgency": "MEDIUM",
        "sentiment": "POSITIVE",
        "current_node": "intake_classify",
        "node_history": state["node_history"] + ["intake_classify"],
    }
    state.update(intake_update)
    assert state["intent"] == "MEETING_REQUEST"
    assert state["current_node"] == "intake_classify"
    assert state["node_history"] == ["intake_classify"]

    # Node 2: research_enrichment
    research_update = {
        "company_name": "MidMarket Inc",
        "headcount": 150,
        "headcount_range": "100-250",
        "current_node": "research_enrichment",
        "node_history": state["node_history"] + ["research_enrichment"],
    }
    state.update(research_update)
    assert state["headcount"] == 150
    assert state["node_history"] == ["intake_classify", "research_enrichment"]


def test_specialist_node_structured_output_schemas():
    """Verify all 11 specialist node Pydantic output schemas and state update generation."""
    # 1. IntakeClassifyOutput
    intake = IntakeClassifyOutput(
        intent="INQUIRY",
        sentiment="NEUTRAL",
        urgency="HIGH",
        sender_name="Alice Smith",
        sender_role="VP of Engineering",
        sender_domain="techcorp.com",
        is_spam=False,
    )
    update = intake.to_state_update()
    assert update["intent"] == "INQUIRY"
    assert update["sender_role"] == "VP of Engineering"

    # 2. ResearchEnrichmentOutput
    research = ResearchEnrichmentOutput(
        company_name="TechCorp",
        company_domain="techcorp.com",
        industry="Enterprise Technology",
        headcount=800,
        headcount_range="500-1000",
        tech_stack=["Okta", "AWS", "Kubernetes"],
    )
    assert research.headcount == 800

    # 3. CrmLookupOutput
    crm = CrmLookupOutput(
        crm_account_id=None,
        crm_lead_id="lead-netnew-101",
        is_net_new_lead=True,
        prior_interactions_count=0,
    )
    assert crm.is_net_new_lead is True

    # 4. KnowledgeRetrievalOutput
    rag = KnowledgeRetrievalOutput(
        retrieval_query="SOC-2 compliance and enterprise pricing tier 3",
        citations=[
            {
                "doc_id": "compliance",
                "section": "soc2_summary:scope",
                "content": "SOC-2 Type II",
                "score": 0.95,
            },
            {
                "doc_id": "pricing",
                "section": "enterprise_rate_card:tier_3",
                "content": "Enterprise rate card",
                "score": 0.92,
            },
        ],
        knowledge_gap=False,
        retrieval_confidence=0.94,
    )
    assert len(rag.citations) == 2
    assert rag.knowledge_gap is False

    # 5. LeadQualificationOutput
    qual = LeadQualificationOutput(
        icp_score=88.0,
        icp_breakdown={"size": 100, "role": 80, "need": 90, "domain": 100},
        lead_tier="TIER_1_ENTERPRISE",
        assigned_territory="NORTH_AMERICA",
        assigned_ae_id="ae-sarah-101",
        assigned_ae_name="Sarah Jenkins",
        assigned_ae_email="sarah.jenkins@techopscorp.com",
        estimated_acv=Decimal("35000.00"),
    )
    assert qual.icp_score == 88.0
    assert qual.lead_tier == "TIER_1_ENTERPRISE"
    assert qual.estimated_acv == Decimal("35000.00")

    # 6. ResponseGeneratorOutput
    resp = ResponseGeneratorOutput(
        draft_subject="Re: TechOps Corp SOC-2 Compliance and Enterprise Pricing",
        draft_response="Thank you for contacting TechOps Corp. We maintain annual SOC-2 Type II certification [compliance:soc2_summary:scope] and provide enterprise pricing [pricing:enterprise_rate_card:tier_3].",
        used_citations=[
            "[compliance:soc2_summary:scope]",
            "[pricing:enterprise_rate_card:tier_3]",
        ],
        response_confidence=0.96,
        ungrounded_claims=[],
    )
    assert len(resp.used_citations) == 2
    assert resp.response_confidence == 0.96

    # 7. PolicyEvalOutput
    policy = PolicyEvalOutput(
        requires_hitl=True,
        hitl_reasons=["Estimated ACV > $25,000.00 threshold"],
        hitl_status="PENDING",
    )
    assert policy.requires_hitl is True

    # 8. DocumentGenerateOutput
    doc = DocumentGenerateOutput(
        briefing_packet_url="https://storage.techopscorp.internal/packets/techcorp_briefing.pdf",
        briefing_packet_id="doc-packet-101",
    )
    assert doc.briefing_packet_id == "doc-packet-101"

    # 9. DispatchSyncOutput
    dispatch = DispatchSyncOutput(
        email_sent=True,
        email_dispatch_id="email-disp-999",
        calendar_event_id="cal-evt-888",
        meeting_link="https://meet.techopscorp.com/techcorp-briefing",
        meeting_time="2026-12-05T15:00:00Z",
        crm_synced=True,
        followup_task_id="task-crm-777",
    )
    assert dispatch.email_sent is True
    assert dispatch.crm_synced is True

    # 10. FollowupScheduleOutput
    followup = FollowupScheduleOutput(
        followup_scheduled=True,
        followup_due_date="2026-12-10T09:00:00Z",
        followup_silence_days=3,
        followup_status="PENDING_EXPIRY",
    )
    assert followup.followup_scheduled is True

    # 11. AuditCloseOutput
    close = AuditCloseOutput(
        workflow_status="COMPLETED",
        episodic_record_id="ep-rec-101",
        account_dossier_updated=True,
        audit_log_id="audit-log-101",
    )
    assert close.workflow_status == "COMPLETED"


def test_fake_llm_with_structured_output_sync_and_async():
    """Verify FakeChatModel.with_structured_output produces valid typed Pydantic instances offline."""
    llm = get_llm(provider="fake")
    assert isinstance(llm, FakeChatModel)

    structured_llm = llm.with_structured_output(IntakeClassifyOutput)

    # Sync invocation
    result = structured_llm.invoke(
        [HumanMessage(content="From: alice@techcorp.com\nNeed enterprise pricing.")]
    )
    assert isinstance(result, IntakeClassifyOutput)
    assert result.intent in {
        "INQUIRY",
        "MEETING_REQUEST",
        "COMPLAINT",
        "SPAM",
        "SECURITY",
    }
    assert result.sentiment in {"POSITIVE", "NEUTRAL", "NEGATIVE", "FRUSTRATED"}
    assert result.urgency in {"LOW", "MEDIUM", "HIGH", "P1_CRITICAL"}


@pytest.mark.asyncio
async def test_fake_llm_with_structured_output_async():
    """Verify asynchronous ainvoke with structured outputs across specialist schemas."""
    llm = get_llm(provider="fake")
    structured_llm = llm.with_structured_output(ResponseGeneratorOutput)

    result = await structured_llm.ainvoke(
        [HumanMessage(content="Draft an enterprise response with citations.")]
    )
    assert isinstance(result, ResponseGeneratorOutput)
    assert len(result.draft_subject) > 0
    assert len(result.draft_response) > 0
    assert result.response_confidence >= 0.0


def test_fake_llm_register_custom_structured_response():
    """Verify FakeChatModel can register custom canned responses for specific schema types."""
    llm = FakeChatModel()

    custom_intake = IntakeClassifyOutput(
        intent="SECURITY",
        sentiment="FRUSTRATED",
        urgency="P1_CRITICAL",
        sender_name="Security Officer",
        sender_role="CISO",
        sender_domain="bank.org",
        is_spam=False,
    )
    llm.register_structured_response(IntakeClassifyOutput, custom_intake)

    structured_llm = llm.with_structured_output(IntakeClassifyOutput)
    res = structured_llm.invoke([HumanMessage(content="Urgent vulnerability report")])

    assert res == custom_intake
    assert res.sender_role == "CISO"
    assert res.urgency == "P1_CRITICAL"


def test_canonical_techops_enterprise_reference_scenario_structured_output():
    """Verify canonical TechOps Corp Enterprise Reference Scenario produces exact values offline."""
    llm = FakeChatModel()

    # Pre-register reference scenario outputs
    ref_intake = IntakeClassifyOutput(
        intent="INQUIRY",
        sentiment="NEUTRAL",
        urgency="HIGH",
        sender_name="Alice Smith",
        sender_role="VP of Engineering",
        sender_domain="techcorp.com",
        is_spam=False,
    )
    ref_qual = LeadQualificationOutput(
        icp_score=88.0,
        icp_breakdown={"size": 100, "role": 80, "need": 90, "domain": 100},
        lead_tier="TIER_1_ENTERPRISE",
        assigned_territory="NORTH_AMERICA",
        assigned_ae_id="ae-sarah-101",
        assigned_ae_name="Sarah Jenkins",
        assigned_ae_email="sarah.jenkins@techopscorp.com",
        estimated_acv=Decimal("35000.00"),
    )
    ref_resp = ResponseGeneratorOutput(
        draft_subject="Re: TechOps Corp Enterprise Inbound — SOC-2 & Okta SCIM",
        draft_response="Thank you for reaching out. TechOps Corp maintains annual SOC-2 Type II certification [compliance:soc2_summary:scope] and supports Okta SCIM integration under our Enterprise tier [pricing:enterprise_rate_card:tier_3].",
        used_citations=[
            "[compliance:soc2_summary:scope]",
            "[pricing:enterprise_rate_card:tier_3]",
        ],
        response_confidence=0.98,
        ungrounded_claims=[],
    )
    ref_policy = PolicyEvalOutput(
        requires_hitl=True,
        hitl_reasons=["Estimated ACV $35,000.00 > $25,000.00 threshold"],
        hitl_status="PENDING",
    )

    llm.register_structured_response(IntakeClassifyOutput, ref_intake)
    llm.register_structured_response(LeadQualificationOutput, ref_qual)
    llm.register_structured_response(ResponseGeneratorOutput, ref_resp)
    llm.register_structured_response(PolicyEvalOutput, ref_policy)

    # Assert exact retrieval
    assert (
        llm.with_structured_output(IntakeClassifyOutput)
        .invoke([HumanMessage(content="")])
        .sender_role
        == "VP of Engineering"
    )
    assert (
        llm.with_structured_output(LeadQualificationOutput)
        .invoke([HumanMessage(content="")])
        .icp_score
        == 88.0
    )
    assert llm.with_structured_output(LeadQualificationOutput).invoke(
        [HumanMessage(content="")]
    ).estimated_acv == Decimal("35000.00")
    assert (
        llm.with_structured_output(PolicyEvalOutput)
        .invoke([HumanMessage(content="")])
        .requires_hitl
        is True
    )
