"""Response generator specialist node (Phase 9 Task P9-7, Email Agent).

Proves:
- F7: Assemble grounded outbound draft email body with inline [DocID:Section] citations.
- F7: Block ungrounded claims and hallucinated citations via detect_and_block_ungrounded_claims.
- F7: Handle KNOWLEDGE_GAP state by blocking factual assertions and generating safe deferrals.
- F18: Cache response draft and citation audit in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError

from agents.state import AgentState, ResponseGeneratorOutput
from backend.app.core.guardrails import scan_and_wrap_untrusted_content
from backend.app.core.llm import get_llm
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService
from rag.citation import KnowledgeCitation, extract_citation_tokens
from rag.retriever import detect_and_block_ungrounded_claims

logger = get_logger(__name__)


def _build_deterministic_draft(
    prospect_name: str | None,
    subject: str,
    citations: list[KnowledgeCitation],
    has_gap: bool,
    assigned_ae: str | None,
) -> tuple[str, str, float]:
    """Assemble fallback deterministic draft response grounded strictly in citations."""
    greeting_name = (prospect_name or "there").split(" ")[0]
    outbound_subject = (
        f"Re: {subject.removeprefix('Re: ').strip()}"
        if subject
        else "Regarding your inquiry with Nexora"
    )

    if has_gap or not citations:
        draft = (
            f"Hi {greeting_name},\n\n"
            "Thank you for contacting Nexora. Our solution architecture and engineering "
            "specialist team is currently reviewing your technical requirements. An enterprise "
            "specialist will follow up with specific documentation and verified answers shortly.\n\n"
            f"Best regards,\n{assigned_ae or 'The Nexora Team'}"
        )
        return outbound_subject, draft, 0.70

    # Grounded enterprise response incorporating verified citations
    citation_blocks = []
    for cit in citations:
        citation_blocks.append(f"{cit.content} {cit.citation_token}")

    joined_points = "\n\n".join(citation_blocks)
    draft = (
        f"Hi {greeting_name},\n\n"
        "Thank you for reaching out to Nexora. Regarding your inquiry, here are verified details "
        f"from our engineering and compliance documentation:\n\n{joined_points}\n\n"
        "Please let us know if you would like to schedule a deep-dive demonstration or technical review.\n\n"
        f"Best regards,\n{assigned_ae or 'The Nexora Team'}"
    )
    return outbound_subject, draft, 0.95


async def response_generator_node(
    state: AgentState,
    llm: BaseChatModel | None = None,
    memory_service: MemoryService | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute response_generator specialist node (Email Agent).

    Assembles grounded draft response with inline citations, validates grounding against
    retrieved citations via detect_and_block_ungrounded_claims (F7), blocks ungrounded claims
    if KNOWLEDGE_GAP is present, and caches state updates in working memory.
    """
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="response_generator",
        agent_name="Email Agent",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing response_generator node",
            extra={"task_id": task_id, "node": "response_generator"},
        )

        inbound = dict(state.get("inbound_email") or {})
        subject = str(inbound.get("subject") or "")
        body = str(inbound.get("body") or "")
        raw_name = state.get("prospect_name")
        prospect_name = str(raw_name) if raw_name is not None else None
        assigned_ae = (
            str(state.get("assigned_ae_name"))
            if state.get("assigned_ae_name") is not None
            else None
        )
        has_knowledge_gap = bool(state.get("knowledge_gap", False))

        raw_citations = list(state.get("citations") or [])
        citations_list: list[KnowledgeCitation] = []
        for cit_dict in raw_citations:
            if isinstance(cit_dict, KnowledgeCitation):
                citations_list.append(cit_dict)
            elif isinstance(cit_dict, dict):
                citations_list.append(
                    KnowledgeCitation.from_dict(
                        cit_dict, default_score=cit_dict.get("score", 0.0)
                    )
                )

        # 1. Generate or synthesize draft response
        draft_subject, draft_response, confidence = _build_deterministic_draft(
            prospect_name=prospect_name,
            subject=subject,
            citations=citations_list,
            has_gap=has_knowledge_gap,
            assigned_ae=assigned_ae,
        )

        active_llm = llm or get_llm()
        # If user explicitly supplied custom LLM (e.g. In unit test), invoke it
        if llm is not None and hasattr(active_llm, "with_structured_output"):
            try:
                # Format grounded context with isolation
                wrapped_body, _ = scan_and_wrap_untrusted_content(
                    content=body, source_type="inbound_email"
                )
                system_prompt = (
                    "You are the Nexora Enterprise Email Agent. Draft a professional, accurate "
                    "response to the inbound inquiry using ONLY the provided knowledge citations. "
                    "Every factual claim MUST include its exact inline citation token [DocID:Section]. "
                    "Do NOT extrapolate or invent claims beyond verified citations."
                )
                context_lines = [
                    f"{cit.citation_token}: {cit.content}" for cit in citations_list
                ]
                human_prompt = (
                    f"Inbound Email Subject: {subject}\n"
                    f"Inbound Email Body:\n{wrapped_body}\n\n"
                    f"Verified Citations:\n"
                    + ("\n".join(context_lines) or "NONE (KNOWLEDGE GAP)")
                )
                structured_llm = active_llm.with_structured_output(
                    ResponseGeneratorOutput
                )
                raw_res = await structured_llm.ainvoke(
                    [
                        SystemMessage(content=system_prompt),
                        HumanMessage(content=human_prompt),
                    ]
                )
                extracted = (
                    raw_res
                    if isinstance(raw_res, ResponseGeneratorOutput)
                    else ResponseGeneratorOutput.model_validate(raw_res)
                )
                if extracted.draft_response:
                    draft_response = extracted.draft_response
                if extracted.draft_subject:
                    draft_subject = extracted.draft_subject
                if extracted.response_confidence:
                    confidence = extracted.response_confidence
            except (ValueError, TypeError, RuntimeError, ValidationError) as exc:
                logger.warning(
                    f"Structured LLM response generation fallback: {exc}",
                    extra={"task_id": task_id},
                )

        # 2. Enforce Deterministic Citation Grounding & Block Ungrounded Claims (F7)
        sanitized_draft, blocked_reasons = detect_and_block_ungrounded_claims(
            draft_text=draft_response,
            citations=citations_list,
            has_knowledge_gap=has_knowledge_gap,
        )

        used_tokens = extract_citation_tokens(sanitized_draft)
        valid_used = [
            tok
            for tok in used_tokens
            if any(cit.matches_token(tok) for cit in citations_list)
        ]

        if has_knowledge_gap and not blocked_reasons:
            blocked_reasons.append("KNOWLEDGE_GAP in state: factual claims blocked.")

        # 3. Cache in Working Memory (F18)
        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=state.get("session_id"),
                        current_node="response_generator",
                    )
                working_state.current_node = "response_generator"
                working_state.scratchpad["response_generation"] = {
                    "draft_subject": draft_subject,
                    "draft_response": sanitized_draft,
                    "used_citations": valid_used,
                    "response_confidence": confidence,
                    "ungrounded_claims": blocked_reasons,
                }
                await memory_service.set_working_state(working_state)
            except (ValueError, TypeError, RuntimeError) as mem_exc:
                logger.error(
                    f"Failed to persist working memory during response_generator: {mem_exc}",
                    extra={"task_id": task_id},
                )

        output_result = {
            "current_node": "response_generator",
            "node_history": state.get("node_history", []) + ["response_generator"],
            "draft_subject": draft_subject,
            "draft_response": sanitized_draft,
            "used_citations": valid_used,
            "response_confidence": confidence,
            "ungrounded_claims": blocked_reasons,
        }
        span.set_output(output_result)
        return output_result
