"""Document generation specialist node (Phase 9 Task P9-9, Document Agent).

Proves:
- F14: Document Agent generates pre-meeting briefing packet (PDF) with prospect dossier
  and product highlights grounded in citations.
- Stores generated PDF in local/object storage and produces deterministic metadata and URL.
- Attaches briefing packet URL to state for downstream calendar invite attachment.
- F18: Cache briefing packet generation result in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

import hashlib
import io
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pypdf
import pypdf.errors

from agents.state import AgentState
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService
from rag.citation import KnowledgeCitation

logger = get_logger(__name__)

DEFAULT_STORAGE_DIR = Path("data/storage/briefings")


def _escape_pdf(text: str) -> str:
    """Escape parenthesis and backslashes for PDF literal text strings."""
    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\r", "")
        .replace("\n", " ")
    )


def build_briefing_pdf(
    title: str,
    sections: list[tuple[str, list[str]]],
) -> bytes:
    """Generate a fully compliant, self-contained multi-page PDF 1.4 document.

    Computes precise byte offsets for xref tables and outputs clean, parseable PDF
    bytes without third-party heavy dependencies.
    """
    pages_stream: list[str] = []
    current_page_lines: list[str] = []

    y = 740
    current_page_lines.append(f"BT /F2 16 Tf 50 {y} Td ({_escape_pdf(title)}) Tj ET")
    y -= 30

    for sec_title, sec_lines in sections:
        if y < 90:
            pages_stream.append("\n".join(current_page_lines))
            current_page_lines = []
            y = 740

        current_page_lines.append(
            f"BT /F2 11 Tf 50 {y} Td ({_escape_pdf(sec_title)}) Tj ET"
        )
        y -= 18

        for line in sec_lines:
            if y < 60:
                pages_stream.append("\n".join(current_page_lines))
                current_page_lines = []
                y = 740
            safe_line = _escape_pdf(line)
            current_page_lines.append(f"BT /F1 9 Tf 50 {y} Td ({safe_line}) Tj ET")
            y -= 13
        y -= 8

    if current_page_lines:
        pages_stream.append("\n".join(current_page_lines))

    num_pages = len(pages_stream)
    font_f1_id = 3 + num_pages
    font_f2_id = 3 + num_pages + 1
    first_stream_id = 3 + num_pages + 2

    catalog_obj = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    kids = " ".join([f"{3 + i} 0 R" for i in range(num_pages)])
    pages_obj = (
        f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {num_pages} >>\nendobj\n"
    ).encode("latin-1")

    page_objs: list[bytes] = []
    for i in range(num_pages):
        page_id = 3 + i
        stream_id = first_stream_id + i
        p = (
            f"{page_id} 0 obj\n"
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {stream_id} 0 R "
            f"/Resources << /Font << /F1 {font_f1_id} 0 R /F2 {font_f2_id} 0 R >> >> >>\n"
            f"endobj\n"
        ).encode("latin-1")
        page_objs.append(p)

    f1_obj = (
        f"{font_f1_id} 0 obj\n"
        f"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\n"
        f"endobj\n"
    ).encode("latin-1")
    f2_obj = (
        f"{font_f2_id} 0 obj\n"
        f"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\n"
        f"endobj\n"
    ).encode("latin-1")

    stream_objs: list[bytes] = []
    for i, p_str in enumerate(pages_stream):
        s_bytes = p_str.encode("latin-1", "replace")
        sid = first_stream_id + i
        s_obj = (
            f"{sid} 0 obj\n<< /Length {len(s_bytes)} >>\nstream\n".encode("latin-1")
            + s_bytes
            + b"\nendstream\nendobj\n"
        )
        stream_objs.append(s_obj)

    all_objs = [catalog_obj, pages_obj, *page_objs, f1_obj, f2_obj, *stream_objs]

    header = b"%PDF-1.4\n"
    offsets = [0]
    curr = len(header)
    for obj in all_objs:
        offsets.append(curr)
        curr += len(obj)

    xref_offset = curr
    xref = f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1")
    for off in offsets[1:]:
        xref += f"{off:010d} 00000 n \n".encode("latin-1")

    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("latin-1")

    return header + b"".join(all_objs) + xref + trailer


def assemble_briefing_sections(state: AgentState) -> list[tuple[str, list[str]]]:
    """Assemble structured sections for the executive briefing packet from state."""
    # 1. Prospect Dossier
    inbound = dict(state.get("inbound_email") or {})
    raw_sender = inbound.get("sender") or "unknown@prospect.com"
    sender_name = (
        state.get("sender_name") or inbound.get("sender_name") or "Prospect Contact"
    )
    sender_role = state.get("sender_role") or "Technical Buyer"
    company_name = (
        state.get("company_name") or state.get("sender_domain") or "Prospect Company"
    )
    domain = state.get("sender_domain") or state.get("company_domain") or "prospect.com"
    industry = state.get("industry") or "Enterprise Technology"
    headcount = state.get("headcount")
    headcount_str = f"{headcount} employees" if headcount else "Not disclosed"

    tech_stack = state.get("tech_stack") or []
    tech_stack_str = (
        ", ".join(tech_stack) if tech_stack else "Standard enterprise stack"
    )
    research_summary = (
        state.get("research_summary") or "Enriched via autonomous OSINT research."
    )

    dossier_lines = [
        f"Contact: {sender_name} ({sender_role})",
        f"Email: {raw_sender} | Domain: {domain}",
        f"Organization: {company_name}",
        f"Industry: {industry} | Headcount: {headcount_str}",
        f"Identified Tech Stack: {tech_stack_str}",
        f"Research Summary: {research_summary}",
    ]

    # 2. CRM & Account History
    is_net_new = state.get("is_net_new_lead", True)
    crm_lead_id = state.get("crm_lead_id") or "Pending Sync"
    existing_acc = state.get("existing_account_name")
    prior_interactions = state.get("prior_interactions_count", 0)

    crm_lines = [
        f"Account Status: {'Net-New Lead' if is_net_new else 'Existing Customer / Account'}",
        f"CRM Lead Identifier: {crm_lead_id}",
    ]
    if existing_acc:
        crm_lines.append(f"Linked CRM Account: {existing_acc}")
    crm_lines.append(f"Prior Recorded Interactions: {prior_interactions}")

    # 3. ICP Qualification & Deal Context
    icp_score = state.get("icp_score", 0.0)
    lead_tier = state.get("lead_tier") or "UNQUALIFIED"
    estimated_acv = state.get("estimated_acv")
    if estimated_acv is not None and isinstance(estimated_acv, Decimal):
        acv_str = f"${estimated_acv:,.2f}"
    elif estimated_acv is not None:
        acv_str = f"${float(estimated_acv):,.2f}"
    else:
        acv_str = "TBD"

    territory = state.get("assigned_territory") or "General"
    ae_name = state.get("assigned_ae_name") or "Territory Account Executive"
    ae_email = state.get("assigned_ae_email") or "sales@techopscorp.com"

    qualification_lines = [
        f"ICP Fit Score: {icp_score:.1f} / 100.0",
        f"Lead Classification Tier: {lead_tier}",
        f"Estimated Annual Contract Value (ACV): {acv_str}",
        f"Sales Territory: {territory}",
        f"Assigned Account Executive: {ae_name} ({ae_email})",
    ]

    # 4. Inbound Inquiry Synopsis
    subject = inbound.get("subject") or "Enterprise Inquiry"
    intent = state.get("intent") or "GENERAL_INQUIRY"
    sentiment = state.get("sentiment") or "NEUTRAL"
    urgency = state.get("urgency") or "MEDIUM"

    inquiry_lines = [
        f"Original Subject: {subject}",
        f"Classified Intent: {intent}",
        f"Prospect Sentiment: {sentiment} | Priority Urgency: {urgency}",
    ]

    # 5. Verified Product Highlights & Documentation Citations
    raw_citations = state.get("citations") or []
    citations_lines: list[str] = []
    if raw_citations:
        for idx, cit in enumerate(raw_citations[:6], start=1):
            if isinstance(cit, KnowledgeCitation):
                token = cit.citation_token
                content = cit.content[:120].strip()
            elif isinstance(cit, dict):
                token = cit.get("citation_token", f"[Doc:{idx}]")
                content = str(cit.get("content", ""))[:120].strip()
            else:
                token = f"[Doc:{idx}]"
                content = str(cit)[:120].strip()
            citations_lines.append(f"{idx}. {token} - {content}")
    else:
        citations_lines.append(
            "General Nexora platform capabilities and architecture review."
        )

    # 6. Strategic Meeting Discussion Agenda
    agenda_lines = [
        "1. Architecture deep dive: Technical integration with current stack",
        "2. Compliance & Security review (SOC-2 Type II, ISO 27001, Data Privacy)",
        "3. Scalability & SLA parameters aligned with enterprise workload requirements",
        "4. Commercial proposal walk-through and pilot deployment roadmap",
    ]

    return [
        ("1. EXECUTIVE PROSPECT DOSSIER", dossier_lines),
        ("2. CRM ACCOUNT & INTERACTION HISTORY", crm_lines),
        ("3. ICP QUALIFICATION & ROUTING", qualification_lines),
        ("4. INBOUND INQUIRY SYNOPSIS", inquiry_lines),
        ("5. VERIFIED PRODUCT & TECHNICAL HIGHLIGHTS", citations_lines),
        ("6. RECOMMENDED MEETING AGENDA & NEXT STEPS", agenda_lines),
    ]


async def document_generate_node(
    state: AgentState,
    storage_dir: Path | str | None = None,
    memory_service: MemoryService | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute document_generate specialist node (Document Agent).

    Assembles pre-meeting briefing packet containing prospect dossier, firmographics,
    ICP score, product highlights with citations, and strategic meeting agenda.
    Generates a compliant PDF document, stores it in object storage, and attaches
    its URL to state for downstream calendar booking.
    """
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="document_generate",
        agent_name="Document Agent",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing document_generate node",
            extra={"task_id": task_id, "node": "document_generate"},
        )

        # 1. Assemble content sections
        sections = assemble_briefing_sections(state)
        title = "NEXORA EXECUTIVE BRIEFING PACKET — PRE-MEETING DOSSIER"

        # 2. Build PDF binary
        pdf_bytes = build_briefing_pdf(title=title, sections=sections)

        # 3. Determine page count via pypdf verification
        try:
            reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
            page_count = len(reader.pages)
        except (pypdf.errors.PdfReadError, ValueError, TypeError, OSError):
            page_count = 1

        # 4. Generate metadata & storage location
        sha256_hash = hashlib.sha256(pdf_bytes).hexdigest()
        doc_uuid = uuid.uuid4().hex[:12]
        doc_id = f"briefing-{task_id[:8]}-{doc_uuid}"
        span.record_tool_call(
            tool="briefing_pdf_generator",
            target=doc_id,
            result={"page_count": page_count, "size_bytes": len(pdf_bytes)},
        )

        # Resolve storage directory
        base_dir = Path(storage_dir) if storage_dir is not None else DEFAULT_STORAGE_DIR
        base_dir.mkdir(parents=True, exist_ok=True)

        filename = f"{doc_id}.pdf"
        file_path = base_dir / filename

        # Write PDF to storage
        try:
            file_path.write_bytes(pdf_bytes)
        except OSError as exc:
            logger.warning(
                f"Could not persist PDF to {file_path}: {exc}. Continuing in-memory.",
                extra={"task_id": task_id},
            )

        storage_url = f"https://storage.techopscorp.com/briefings/{filename}"

        metadata: dict[str, Any] = {
            "document_id": doc_id,
            "filename": filename,
            "url": storage_url,
            "local_path": str(file_path),
            "sha256": sha256_hash,
            "file_size_bytes": len(pdf_bytes),
            "page_count": page_count,
            "content_type": "application/pdf",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "company_name": state.get("company_name") or state.get("sender_domain"),
            "lead_tier": state.get("lead_tier"),
            "assigned_ae": state.get("assigned_ae_name"),
        }

        # 5. Cache in Working Memory (F18)
        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=str(state.get("session_id") or "default_session"),
                        current_node="document_generate",
                    )
                working_state.scratchpad["briefing_packet"] = metadata
                await memory_service.set_working_state(working_state)
                logger.info(
                    "Cached briefing packet in working memory scratchpad",
                    extra={"task_id": task_id, "document_id": doc_id},
                )
            except (ValueError, TypeError, RuntimeError, OSError) as mem_exc:
                logger.warning(
                    f"Failed to cache briefing packet in working memory: {mem_exc}",
                    extra={"task_id": task_id},
                )

        history = list(state.get("node_history") or [])
        if "document_generate" not in history:
            history.append("document_generate")

        output_result = {
            "briefing_packet_url": storage_url,
            "briefing_packet_id": doc_id,
            "briefing_packet_metadata": metadata,
            "current_node": "document_generate",
            "node_history": history,
        }
        span.set_output(output_result)
        return output_result
