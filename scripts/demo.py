"""Canonical end-to-end CLI demo runner for `make demo` (Phase 11 Task P11-3).

Proves N4:
- Executes the full 12-node TechOps Corp Enterprise Reference Scenario 100% offline
  (LLM_PROVIDER=fake, VECTOR_STORE=memory, USE_FAKE_REDIS=true, in-memory SQLite).
- Indexes real sample_data/ collateral into HybridRetriever (BM25 + dense vector + RRF).
- Pauses at the durable LangGraph `interrupt_before=["hitl_wait"]` boundary, persists
  the review dossier to `hitl_approval_queue`, simulates operator sign-off via
  `ApprovalService`, and resumes through dispatch, follow-up, and audit close.
- Prints every node stage in canonical order and validates the executed trace.

Usage:
    make demo
    make demo BODY="Custom inbound email body..."
    python3 -m scripts.demo --json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

# Ensure 100% offline defaults BEFORE importing settings-dependent modules
os.environ.setdefault("LLM_PROVIDER", "fake")
os.environ.setdefault("EMBEDDING_PROVIDER", "fake")
os.environ.setdefault("VECTOR_STORE", "memory")
os.environ.setdefault("USE_FAKE_REDIS", "true")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

import fakeredis.aioredis
from langchain_core.runnables import RunnableConfig

from agents.graph import build_graph
from agents.state import AgentState, create_initial_agent_state
from backend.app.core.db import get_sessionmaker, init_db
from backend.app.core.llm import get_embedding_model
from backend.app.core.logging import get_logger
from backend.app.core.observability import (
    NodeTracer,
    WorkflowEvent,
    WorkflowEventWriter,
    trace_context,
)
from backend.app.models.workflow import InboundInquiry, WorkflowSession
from backend.app.services.approval_service import ApprovalService
from memory.checkpoint import RedisSaver
from memory.service import MemoryService
from rag.chunker import SemanticChunker
from rag.parser import DocumentParser
from rag.retriever import BM25Index, HybridRetriever
from rag.vector_store import InMemoryVectorStore

logger = get_logger(__name__)

CANONICAL_SENDER = "david.chen@techcorp.com"
CANONICAL_RECIPIENT = "sales@techopscorp.com"
CANONICAL_SUBJECT = "Inquiry: TechOps Corp Enterprise Tier & Security Controls"
CANONICAL_BODY = (
    "Hi TechOps team,\n\n"
    "We are evaluating your Autonomous Operations Agent for our 800-seat engineering "
    "organization in FinTech. Do you support SOC-2 Type II, Okta SCIM 2.0, and what "
    "are the enterprise pricing tiers?\n\n"
    "Best,\nDavid Chen\nVP of Technology, TechCorp"
)

EXPECTED_CANONICAL_NODE_SEQUENCE: list[str] = [
    "intake_classify",
    "research_enrichment",
    "crm_lookup",
    "knowledge_retrieval",
    "lead_qualification",
    "response_generator",
    "document_generate",
    "policy_eval",
    "hitl_wait",
    "dispatch_sync",
    "followup_schedule",
    "audit_close",
]


@dataclass
class DemoRunResult:
    """Structured result capturing every stage and artifact of a demo workflow run."""

    task_id: str
    session_id: str
    sender: str
    subject: str
    node_history: list[str]
    intent: str | None
    urgency: str | None
    sentiment: str | None
    company_name: str | None
    headcount: int | None
    industry: str | None
    is_net_new_lead: bool
    citations: list[str]
    icp_score: float
    lead_tier: str
    estimated_acv: Decimal
    requires_hitl: bool
    hitl_reasons: list[str]
    hitl_queue_id: str | None
    hitl_decision: str
    email_sent: bool
    crm_synced: bool
    calendar_event_id: str | None
    meeting_link: str | None
    briefing_packet_url: str | None
    followup_due_date: str | None
    workflow_status: str
    events: list[dict[str, Any]] = field(default_factory=list)
    trace_valid: bool = True
    validation_errors: list[str] = field(default_factory=list)

    def to_json_dict(self) -> dict[str, Any]:
        """Serialize result to JSON-safe dictionary with exact Decimal string formatting."""
        data = asdict(self)
        data["estimated_acv"] = f"{self.estimated_acv:.2f}"
        return data


def _build_offline_demo_retriever() -> HybridRetriever:
    """Index sample_data/ enterprise collateral into an offline HybridRetriever (BM25 + Vector)."""
    sample_root = Path(__file__).resolve().parent.parent / "sample_data"
    parser = DocumentParser()
    chunker = SemanticChunker()
    embeddings = get_embedding_model(provider="fake")
    vector_store = InMemoryVectorStore(embedding_model=embeddings)
    bm25_index = BM25Index()

    bm25_corpus: list[dict[str, Any]] = []
    candidate_dirs = ("compliance", "pricing", "products")

    for subdir in candidate_dirs:
        dir_path = sample_root / subdir
        if not dir_path.exists():
            continue
        for md_file in sorted(dir_path.glob("*.md")):
            doc_id = f"{subdir}:{md_file.stem}"
            parsed = parser.parse_file(md_file, doc_id=doc_id)
            chunks = chunker.chunk_document(parsed)
            if not chunks:
                continue

            texts: list[str] = []
            metadatas: list[dict[str, Any]] = []
            ids: list[str] = []
            for chunk in chunks:
                chunk_id = f"{doc_id}::{chunk.chunk_index}"
                meta = {
                    "doc_id": doc_id,
                    "section": chunk.section,
                    "citation_str": chunk.citation,
                    "content": chunk.content,
                }
                texts.append(chunk.content)
                metadatas.append(meta)
                ids.append(chunk_id)
                bm25_corpus.append(
                    {
                        "id": chunk_id,
                        "doc_id": doc_id,
                        "section": chunk.section,
                        "citation_str": chunk.citation,
                        "content": chunk.content,
                    }
                )

            vector_store.add_texts(texts=texts, metadatas=metadatas, ids=ids)

    if bm25_corpus:
        bm25_index.fit(bm25_corpus)

    return HybridRetriever(
        vector_store=vector_store,
        bm25_index=bm25_index,
    )


def _normalize_citation_tokens(state: MappingLike) -> list[str]:
    """Extract canonical [DocID:Section] citation strings from final AgentState."""
    tokens: list[str] = []
    seen: set[str] = set()
    for raw in state.get("citations") or []:
        tok: str | None = None
        if isinstance(raw, str):
            tok = raw.strip()
        elif isinstance(raw, dict):
            tok = raw.get("citation_str") or (
                f"[{raw['doc_id']}:{raw['section']}]"
                if raw.get("doc_id") and raw.get("section")
                else None
            )
        if tok and tok not in seen:
            seen.add(tok)
            tokens.append(tok)
    if not tokens:
        for raw in state.get("used_citations") or []:
            if isinstance(raw, str) and raw.strip() and raw.strip() not in seen:
                seen.add(raw.strip())
                tokens.append(raw.strip())
    return tokens


MappingLike = dict[str, Any] | AgentState


def validate_demo_trace(
    result: DemoRunResult,
    *,
    canonical: bool = True,
) -> list[str]:
    """Validate executed LangGraph node sequence and golden invariants."""
    errors: list[str] = []

    if canonical:
        if result.node_history != EXPECTED_CANONICAL_NODE_SEQUENCE:
            errors.append(
                f"Expected canonical node sequence {EXPECTED_CANONICAL_NODE_SEQUENCE}, "
                f"got {result.node_history}"
            )
        if result.icp_score != 88.0:
            errors.append(f"Expected golden ICP score 88.0, got {result.icp_score}")
        if result.lead_tier != "TIER_1_ENTERPRISE":
            errors.append(
                f"Expected lead_tier 'TIER_1_ENTERPRISE', got '{result.lead_tier}'"
            )
        if result.estimated_acv <= Decimal("25000.00"):
            errors.append(
                f"Expected estimated_acv > $25,000.00, got ${result.estimated_acv:.2f}"
            )
        if not result.requires_hitl:
            errors.append("Expected deterministic HITL policy gate to trigger")
        if not result.hitl_queue_id:
            errors.append("Expected hitl_queue_id persisted in hitl_approval_queue")
        if result.hitl_decision == "APPROVED":
            if not result.email_sent:
                errors.append("Expected email_sent=True after operator approval")
            if not result.crm_synced:
                errors.append("Expected crm_synced=True after operator approval")
            if not result.calendar_event_id:
                errors.append("Expected calendar_event_id after operator approval")
            if result.workflow_status != "COMPLETED":
                errors.append(
                    f"Expected workflow_status='COMPLETED', got '{result.workflow_status}'"
                )
        if not result.citations:
            errors.append("Expected at least one grounded [DocID:Section] citation")
    else:
        if "intake_classify" not in result.node_history:
            errors.append("Expected 'intake_classify' in node_history")
        if "audit_close" not in result.node_history:
            errors.append("Expected 'audit_close' in node_history")

    return errors


async def run_demo(
    *,
    body: str | None = None,
    sender: str = CANONICAL_SENDER,
    subject: str = CANONICAL_SUBJECT,
    auto_approve: bool = True,
    reject: bool = False,
    validate_canonical: bool | None = None,
) -> DemoRunResult:
    """Execute the end-to-end NEXORA LangGraph workflow offline and return structured trace."""
    effective_body = body if body is not None else CANONICAL_BODY
    is_canonical = (
        validate_canonical
        if validate_canonical is not None
        else (body is None and auto_approve and not reject)
    )

    await init_db()

    session_id = uuid.uuid4()
    task_id = f"task-demo-{session_id.hex[:10]}"
    trace_id = f"trace-demo-{session_id.hex[:12]}"

    # Persist initial WorkflowSession and InboundInquiry
    async with get_sessionmaker()() as db_session:
        wf_session = WorkflowSession(
            id=session_id,
            task_id=task_id,
            status="RUNNING",
            current_node="intake_classify",
            state_snapshot={"task_id": task_id, "sender": sender, "subject": subject},
        )
        inquiry = InboundInquiry(
            id=uuid.uuid4(),
            workflow_session_id=session_id,
            task_id=task_id,
            sender_email=sender,
            subject=subject,
            body_plain=effective_body,
            status="RUNNING",
        )
        db_session.add(wf_session)
        db_session.add(inquiry)
        await db_session.commit()
        inquiry_id = inquiry.id

    fake_redis = fakeredis.aioredis.FakeRedis()
    saver = RedisSaver(redis_client=fake_redis)
    mem_service = MemoryService()
    event_writer = WorkflowEventWriter()
    demo_tracer = NodeTracer(event_writer=event_writer)
    retriever = _build_offline_demo_retriever()

    initial_state = create_initial_agent_state(
        task_id=task_id,
        session_id=str(session_id),
        sender=sender,
        recipient=CANONICAL_RECIPIENT,
        subject=subject,
        body=effective_body,
        workflow_session_id=str(session_id),
    )

    with tempfile.TemporaryDirectory(prefix="nexora_demo_") as tmp_dir:
        graph = build_graph(
            checkpointer=saver,
            interrupt_before=["hitl_wait"],
            memory_service=mem_service,
            retriever=retriever,
            storage_dir=Path(tmp_dir),
            tracer=demo_tracer,
        )
        config: RunnableConfig = {"configurable": {"thread_id": task_id}}

        with trace_context(trace_id=trace_id):
            # Phase 1: Run up to durable HITL interrupt boundary
            paused_state = await graph.ainvoke(initial_state, config=config)

            hitl_queue_id: str | None = None
            hitl_decision = "AUTO_BYPASS"
            final_state: dict[str, Any] = dict(paused_state)

            snapshot = await graph.aget_state(config)
            if snapshot.next and "hitl_wait" in snapshot.next:
                # Persist HITL queue dossier in DB
                async with get_sessionmaker()() as db_session:
                    approval_service = ApprovalService(db_session)
                    queue_item = await approval_service.enqueue_from_agent_state(
                        paused_state,
                        workflow_session_id=session_id,
                        inquiry_id=inquiry_id,
                    )
                    hitl_queue_id = str(queue_item.id)

                    if reject:
                        await approval_service.reject(
                            approval_id=queue_item.id,
                            actor="operator@techopscorp.com",
                            reason="Demo operator rejected non-standard discount terms.",
                            trace_id=trace_id,
                        )
                        hitl_decision = "REJECTED"
                        await graph.aupdate_state(
                            config,
                            {
                                "hitl_status": "REJECTED",
                                "hitl_queue_id": hitl_queue_id,
                                "workflow_status": "REJECTED",
                                "human_reviewer_id": "operator@techopscorp.com",
                                "human_review_notes": "Demo operator rejected terms.",
                            },
                        )
                    elif auto_approve:
                        await approval_service.approve(
                            approval_id=queue_item.id,
                            actor="operator@techopscorp.com",
                            notes="Approved enterprise Tier 1 proposal in demo runner.",
                            trace_id=trace_id,
                        )
                        hitl_decision = "APPROVED"
                        await graph.aupdate_state(
                            config,
                            {
                                "hitl_status": "APPROVED",
                                "hitl_queue_id": hitl_queue_id,
                                "human_reviewer_id": "operator@techopscorp.com",
                                "human_review_notes": "Approved enterprise Tier 1 proposal.",
                            },
                        )

                # Phase 2: Resume graph execution from RedisSaver checkpoint
                if reject or auto_approve:
                    resumed = await graph.ainvoke(None, config=config)
                    final_state = dict(resumed)

    raw_acv = final_state.get("estimated_acv")
    estimated_acv = (
        raw_acv
        if isinstance(raw_acv, Decimal)
        else Decimal(str(raw_acv))
        if raw_acv is not None
        else Decimal("0.00")
    )
    recorded_events: list[WorkflowEvent] = await event_writer.get_events(
        task_id, limit=500
    )

    result = DemoRunResult(
        task_id=task_id,
        session_id=str(session_id),
        sender=sender,
        subject=subject,
        node_history=list(final_state.get("node_history") or []),
        intent=final_state.get("intent"),
        urgency=final_state.get("urgency"),
        sentiment=final_state.get("sentiment"),
        company_name=final_state.get("company_name"),
        headcount=final_state.get("headcount"),
        industry=final_state.get("industry"),
        is_net_new_lead=bool(final_state.get("is_net_new_lead", True)),
        citations=_normalize_citation_tokens(final_state),
        icp_score=float(final_state.get("icp_score") or 0.0),
        lead_tier=str(final_state.get("lead_tier") or "UNQUALIFIED"),
        estimated_acv=estimated_acv,
        requires_hitl=bool(final_state.get("requires_hitl", False)),
        hitl_reasons=list(final_state.get("hitl_reasons") or []),
        hitl_queue_id=hitl_queue_id,
        hitl_decision=hitl_decision,
        email_sent=bool(final_state.get("email_sent", False)),
        crm_synced=bool(final_state.get("crm_synced", False)),
        calendar_event_id=final_state.get("calendar_event_id"),
        meeting_link=final_state.get("meeting_link"),
        briefing_packet_url=final_state.get("briefing_packet_url"),
        followup_due_date=final_state.get("followup_due_date"),
        workflow_status=str(final_state.get("workflow_status") or "COMPLETED"),
        events=[ev.to_dict() for ev in recorded_events],
    )

    errors = validate_demo_trace(result, canonical=is_canonical)
    result.validation_errors = errors
    result.trace_valid = len(errors) == 0

    await fake_redis.aclose()
    return result


def format_demo_report(result: DemoRunResult) -> str:
    """Format a clear, executive-ready stage-by-stage terminal report for `make demo`."""
    # Map node -> transition duration_ms from telemetry events
    node_timings: dict[str, int] = {}
    for ev in result.events:
        if ev.get("event_type") == "node_transition" and ev.get("node"):
            node_timings[str(ev["node"])] = int(ev.get("duration_ms") or 0)

    def _timing(node: str) -> str:
        ms = node_timings.get(node)
        return f"{ms}ms" if ms is not None else "—"

    lines: list[str] = [
        "=" * 78,
        "  NEXORA — The Autonomous Enterprise Operating System (Canonical Demo Runner)",
        "=" * 78,
        f"  Task ID    : {result.task_id}",
        f"  Session ID : {result.session_id}",
        f"  Subject    : {result.subject}",
        "-" * 78,
        (
            f"  [01] intake_classify       ({_timing('intake_classify'):>5}) | "
            f"intent={result.intent} | urgency={result.urgency} | sentiment={result.sentiment}"
        ),
        (
            f"  [02] research_enrichment   ({_timing('research_enrichment'):>5}) | "
            f"company={result.company_name} | headcount={result.headcount} | industry={result.industry}"
        ),
        (
            f"  [03] crm_lookup            ({_timing('crm_lookup'):>5}) | "
            f"net_new={result.is_net_new_lead}"
        ),
        (
            f"  [04] knowledge_retrieval   ({_timing('knowledge_retrieval'):>5}) | "
            f"citations={', '.join(result.citations) or 'none'}"
        ),
        (
            f"  [05] lead_qualification    ({_timing('lead_qualification'):>5}) | "
            f"ICP Score={result.icp_score:.0f}/100 | tier={result.lead_tier} | ACV=${result.estimated_acv:,.2f}"
        ),
        (
            f"  [06] response_generator    ({_timing('response_generator'):>5}) | "
            f"grounded_citations={len(result.citations)}"
        ),
        (
            f"  [07] document_generate     ({_timing('document_generate'):>5}) | "
            f"briefing_packet={result.briefing_packet_url or 'generated'}"
        ),
        (
            f"  [08] policy_eval           ({_timing('policy_eval'):>5}) | "
            f"HITL required={result.requires_hitl} | reasons={'; '.join(result.hitl_reasons) or 'none'}"
        ),
        (
            f"  [09] hitl_wait             ({_timing('hitl_wait'):>5}) | "
            f"queue_id={result.hitl_queue_id or '—'} | decision={result.hitl_decision}"
        ),
        (
            f"  [10] dispatch_sync         ({_timing('dispatch_sync'):>5}) | "
            f"email_sent={result.email_sent} | crm_synced={result.crm_synced} | "
            f"calendar={result.calendar_event_id or '—'}"
        ),
        (
            f"  [11] followup_schedule     ({_timing('followup_schedule'):>5}) | "
            f"due_date={result.followup_due_date or '—'}"
        ),
        (
            f"  [12] audit_close           ({_timing('audit_close'):>5}) | "
            f"status={result.workflow_status} | telemetry_events={len(result.events)}"
        ),
        "-" * 78,
        f"  Executed Nodes ({len(result.node_history)}): {' -> '.join(result.node_history)}",
    ]

    if result.trace_valid:
        lines.append("  TRACE VALIDATION: PASSED")
    else:
        lines.append("  TRACE VALIDATION: FAILED")
        for err in result.validation_errors:
            lines.append(f"    - {err}")

    lines.append("=" * 78)
    return "\n".join(lines)


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.demo",
        description="Run NEXORA canonical enterprise scenario offline and validate execution trace.",
    )
    parser.add_argument(
        "--body",
        type=str,
        default=None,
        help='Optional custom inbound email body (supports `make demo BODY="..."`).',
    )
    parser.add_argument(
        "--sender",
        type=str,
        default=CANONICAL_SENDER,
        help="Inbound sender email address.",
    )
    parser.add_argument(
        "--subject",
        type=str,
        default=CANONICAL_SUBJECT,
        help="Inbound email subject line.",
    )
    parser.add_argument(
        "--reject",
        action="store_true",
        help="Simulate operator rejection at the HITL approval gate instead of approval.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output machine-readable JSON summary instead of formatted terminal table.",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `make demo`."""
    args = _parse_args(argv)
    result = asyncio.run(
        run_demo(
            body=args.body,
            sender=args.sender,
            subject=args.subject,
            auto_approve=not args.reject,
            reject=args.reject,
        )
    )

    if args.as_json:
        sys.stdout.write(json.dumps(result.to_json_dict(), indent=2) + "\n")
    else:
        sys.stdout.write(format_demo_report(result) + "\n")

    return 0 if result.trace_valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
