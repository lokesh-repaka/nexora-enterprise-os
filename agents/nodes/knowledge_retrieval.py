"""Knowledge retrieval specialist node (Phase 9 Task P9-5, Knowledge Agent).

Proves:
- F6: Hybrid RAG retrieval (BM25 + Dense vector search + RRF fusion + Reranker).
- F7: Citation assembly with canonical [DocID:Section] citation tokens.
- F7: Deterministic KNOWLEDGE_GAP propagation to AgentState when score < threshold.
- F18: Cache retrieved knowledge in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from typing import Any

from agents.state import AgentState
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService
from rag.retriever import DEFAULT_MIN_SIMILARITY_THRESHOLD, HybridRetriever

logger = get_logger(__name__)


def get_default_retriever() -> HybridRetriever:
    """Return default configured HybridRetriever instance."""
    return HybridRetriever()


async def knowledge_retrieval_node(
    state: AgentState,
    retriever: HybridRetriever | None = None,
    memory_service: MemoryService | None = None,
    min_similarity_threshold: float = DEFAULT_MIN_SIMILARITY_THRESHOLD,
    top_k: int = 4,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute knowledge_retrieval specialist node (Knowledge Agent).

    Performs hybrid retrieval against enterprise RAG corpus (dense vector + sparse BM25
    + RRF + reranking). Formats grounded citations with canonical [DocID:Section] tokens.
    Determines if a KNOWLEDGE_GAP exists and updates state and working memory accordingly.
    """
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="knowledge_retrieval",
        agent_name="Knowledge Agent",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing knowledge_retrieval node",
            extra={"task_id": task_id, "node": "knowledge_retrieval"},
        )

        inbound = dict(state.get("inbound_email") or {})
        subject = str(inbound.get("subject") or "").strip()
        body = str(inbound.get("body") or "").strip()

        # Build retrieval query from subject and body
        query_parts = []
        if subject:
            query_parts.append(subject)
        if body:
            query_parts.append(body)
        raw_query = " ".join(query_parts).strip()

        active_retriever = retriever or get_default_retriever()
        retrieval_result = active_retriever.retrieve_with_gap_check(
            query=raw_query,
            top_k=top_k,
            min_similarity_threshold=min_similarity_threshold,
        )
        span.record_tool_call(
            tool="hybrid_rag_retrieval",
            target=raw_query,
            result={
                "citations_count": len(retrieval_result.citations),
                "has_knowledge_gap": retrieval_result.has_knowledge_gap,
                "top_score": retrieval_result.top_score,
            },
        )

        citations_payload: list[dict[str, Any]] = [
            {
                **cit.model_dump(),
                "citation_token": cit.citation_token,
            }
            for cit in retrieval_result.citations
        ]
        retrieved_chunks_payload: list[dict[str, Any]] = [
            {
                "doc_id": cit.doc_id,
                "section": cit.section,
                "chunk_id": getattr(cit, "chunk_id", None)
                or cit.metadata.get("chunk_id"),
                "score": cit.score,
                "content": cit.content,
            }
            for cit in retrieval_result.citations
        ]

        # Working Memory Caching (F18)
        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=state.get("session_id"),
                        current_node="knowledge_retrieval",
                    )
                working_state.current_node = "knowledge_retrieval"
                working_state.scratchpad["retrieval_query"] = retrieval_result.query
                working_state.scratchpad["retrieved_citations"] = citations_payload
                working_state.scratchpad["knowledge_gap"] = (
                    retrieval_result.has_knowledge_gap
                )
                working_state.scratchpad["retrieval_confidence"] = (
                    retrieval_result.top_score
                )
                await memory_service.set_working_state(working_state)
            except (ValueError, TypeError, RuntimeError) as mem_exc:
                logger.error(
                    f"Failed to persist working memory during knowledge_retrieval: {mem_exc}",
                    extra={"task_id": task_id},
                )

        output_result = {
            "current_node": "knowledge_retrieval",
            "node_history": state.get("node_history", []) + ["knowledge_retrieval"],
            "retrieval_query": retrieval_result.query,
            "citations": citations_payload,
            "retrieved_chunks": retrieved_chunks_payload,
            "knowledge_gap": retrieval_result.has_knowledge_gap,
            "retrieval_confidence": retrieval_result.top_score,
        }
        span.set_output(output_result)
        return output_result
