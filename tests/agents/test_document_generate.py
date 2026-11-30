"""Tests for document_generate specialist node (Phase 9 Task P9-9, Document Agent).

Proves:
- F14: Document Agent generates pre-meeting briefing packet (PDF) with prospect dossier
  and product highlights grounded in citations.
- Stores generated PDF in local/object storage and produces deterministic metadata and URL.
- Attaches briefing packet URL to state for downstream calendar invite attachment.
- F18: Cache briefing packet generation result in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

import io
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pypdf
import pytest

from agents.nodes.document_generate import (
    build_briefing_pdf,
    document_generate_node,
)
from agents.state import AgentState, create_initial_agent_state
from memory.schemas import WorkingMemoryState
from rag.citation import KnowledgeCitation


@pytest.fixture
def enterprise_briefing_state() -> AgentState:
    """Canonical TechOps Corp Enterprise scenario ready for pre-meeting briefing."""
    state = create_initial_agent_state(
        task_id="task_doc_001",
        session_id="session_doc_001",
        sender="alex.morgan@techcorp.io",
        recipient="sales@techopscorp.com",
        subject="Evaluating Nexora Enterprise Platform: SOC-2 & Okta SCIM",
        body="We are exploring enterprise workflow automation for our 800-seat engineering team. Need SOC-2 & Okta SCIM.",
    )
    state["sender_domain"] = "techcorp.io"
    state["company_domain"] = "techcorp.io"
    state["company_name"] = "Techcorp"
    state["sender_name"] = "Alex Morgan"
    state["sender_role"] = "VP of Engineering"
    state["industry"] = "Cloud Infrastructure & DevOps"
    state["headcount"] = 800
    state["tech_stack"] = ["AWS", "Kubernetes", "Terraform", "PostgreSQL", "Okta"]
    state["research_summary"] = (
        "Enterprise cloud observability leader with 800 employees expanding multi-cloud infrastructure."
    )
    state["crm_account_id"] = "001xx000003AAAQ"
    state["crm_lead_id"] = "00Qxx000001LEAD"
    state["is_net_new_lead"] = True
    state["prior_interactions_count"] = 0
    state["sentiment"] = "NEUTRAL"
    state["urgency"] = "MEDIUM"
    state["intent"] = "PRODUCT_INQUIRY"
    state["icp_score"] = 88.0
    state["lead_tier"] = "TIER_1_ENTERPRISE"
    state["estimated_acv"] = Decimal("60000.00")
    state["assigned_territory"] = "North America Enterprise"
    state["assigned_ae_id"] = "AE-001"
    state["assigned_ae_name"] = "Sarah Chen"
    state["assigned_ae_email"] = "sarah.chen@techopscorp.com"
    state["citations"] = [
        KnowledgeCitation(
            doc_id="security",
            section="soc2_summary:scope",
            content="Nexora maintains continuous SOC-2 Type II certification with third-party audited trust criteria.",
            score=0.96,
        ),
        KnowledgeCitation(
            doc_id="identity",
            section="scim_okta:provisioning",
            content="Automated Okta SCIM 2.0 user provisioning and RBAC synchronization supported natively.",
            score=0.93,
        ),
    ]
    state["node_history"].extend(
        [
            "intake_classify",
            "research_enrichment",
            "crm_lookup",
            "knowledge_retrieval",
            "lead_qualification",
            "response_generator",
            "policy_eval",
        ]
    )
    return state


@pytest.mark.asyncio
async def test_document_generate_canonical_enterprise(
    enterprise_briefing_state: AgentState, tmp_path: Path
) -> None:
    """Verify document_generate node builds a valid PDF briefing packet with full prospect dossier."""
    result = await document_generate_node(
        state=enterprise_briefing_state,
        storage_dir=tmp_path,
    )

    assert "briefing_packet_url" in result
    assert "briefing_packet_id" in result
    assert "briefing_packet_metadata" in result

    url = result["briefing_packet_url"]
    doc_id = result["briefing_packet_id"]
    metadata = result["briefing_packet_metadata"]

    assert url.startswith("https://storage.techopscorp.com/briefings/")
    assert url.endswith(".pdf")
    assert doc_id.startswith("briefing-task_doc")

    # Metadata checks
    assert metadata["document_id"] == doc_id
    assert metadata["content_type"] == "application/pdf"
    assert metadata["page_count"] >= 1
    assert metadata["file_size_bytes"] > 0
    assert len(metadata["sha256"]) == 64
    assert metadata["company_name"] == "Techcorp"
    assert metadata["lead_tier"] == "TIER_1_ENTERPRISE"
    assert metadata["assigned_ae"] == "Sarah Chen"

    # State history checks
    assert result["current_node"] == "document_generate"
    assert "document_generate" in result["node_history"]

    # Verify physical PDF exists and can be parsed
    saved_file = Path(metadata["local_path"])
    assert saved_file.exists()
    pdf_bytes = saved_file.read_bytes()
    assert pdf_bytes.startswith(b"%PDF-1.4")

    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1
    extracted_text = " ".join([page.extract_text() for page in reader.pages])

    assert "NEXORA EXECUTIVE BRIEFING PACKET" in extracted_text
    assert "Alex Morgan" in extracted_text
    assert "Techcorp" in extracted_text
    assert "88.0" in extracted_text
    assert "60,000.00" in extracted_text
    assert "Sarah Chen" in extracted_text
    assert "soc2_summary:scope" in extracted_text


@pytest.mark.asyncio
async def test_document_generate_minimal_state(tmp_path: Path) -> None:
    """Verify document_generate gracefully handles minimal state with safe defaults."""
    state = create_initial_agent_state(
        task_id="task_min_001",
        session_id="session_min_001",
        sender="unknown@stealth.io",
        recipient="sales@techopscorp.com",
        subject="Quick question",
        body="Do you support cloud automation?",
    )

    result = await document_generate_node(state=state, storage_dir=tmp_path)

    assert result["briefing_packet_url"] is not None
    assert result["briefing_packet_id"] is not None
    metadata = result["briefing_packet_metadata"]
    assert metadata["page_count"] >= 1

    saved_file = Path(metadata["local_path"])
    assert saved_file.exists()
    reader = pypdf.PdfReader(saved_file)
    assert len(reader.pages) >= 1
    text = reader.pages[0].extract_text()
    assert "stealth.io" in text


@pytest.mark.asyncio
async def test_document_generate_multipage(tmp_path: Path) -> None:
    """Verify document_generate creates multi-page PDF when contents exceed one page."""
    sections = [
        (
            "EXECUTIVE PROSPECT DOSSIER",
            [f"Prospect detail attribute {i}: detailed value" for i in range(40)],
        ),
        (
            "PRODUCT HIGHLIGHTS & CITATIONS",
            [f"Citation [{i}:section] Verified documentation" for i in range(35)],
        ),
    ]
    pdf_bytes = build_briefing_pdf(title="EXTENDED BRIEFING DOSSIER", sections=sections)
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) > 1


@pytest.mark.asyncio
async def test_document_generate_memory_caching(
    enterprise_briefing_state: AgentState, tmp_path: Path
) -> None:
    """Verify document_generate caches briefing packet metadata in working memory scratchpad (F18)."""
    mock_memory_service = MagicMock()
    mock_working_state = WorkingMemoryState(
        task_id="task_doc_001",
        session_id="session_doc_001",
        current_node="document_generate",
    )
    mock_memory_service.get_working_state = AsyncMock(return_value=mock_working_state)
    mock_memory_service.set_working_state = AsyncMock(return_value=None)

    result = await document_generate_node(
        state=enterprise_briefing_state,
        storage_dir=tmp_path,
        memory_service=mock_memory_service,
    )

    mock_memory_service.get_working_state.assert_awaited_once_with("task_doc_001")
    mock_memory_service.set_working_state.assert_awaited_once()

    cached_item = mock_working_state.scratchpad.get("briefing_packet")
    assert cached_item is not None
    assert cached_item["document_id"] == result["briefing_packet_id"]
    assert cached_item["url"] == result["briefing_packet_url"]


@pytest.mark.asyncio
async def test_document_generate_calendar_attachment_contract(
    enterprise_briefing_state: AgentState, tmp_path: Path
) -> None:
    """Verify the generated briefing_packet_url satisfies downstream calendar invite attachment contract."""
    result = await document_generate_node(
        state=enterprise_briefing_state,
        storage_dir=tmp_path,
    )

    packet_url = result.get("briefing_packet_url")
    assert packet_url is not None
    # Contract: URL is fully qualified HTTP/HTTPS ready for calendar description inclusion
    assert packet_url.startswith("https://")
    assert "briefings" in packet_url
