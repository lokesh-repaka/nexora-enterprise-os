"""NEXORA LangGraph Workflow Graph Builder (Phase 10 Task P10-1).

Hierarchical Supervisor LangGraph StateGraph orchestrating the autonomous enterprise
inquiry lifecycle across 12 specialist nodes with durable checkpointing, deterministic
HITL governance interruption, and spam short-circuiting.

Architecture:
    intake_classify → research_enrichment → crm_lookup → knowledge_retrieval
      → lead_qualification → response_generator → document_generate → policy_eval
        ─┬─ hitl_required → hitl_wait (INTERRUPT) ─┐
         └─ auto_dispatch ─────────────────────────┴→ dispatch_sync → followup_schedule → audit_close → END

Proves:
- F1-F20: Complete multi-agent enterprise operating loop.
- N1, N2: Typed AgentState contracts with zero LLM math in routing.
- F11: Durable interruption before hitl_wait using RedisSaver / MemorySaver.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from agents.nodes import (
    audit_close_node,
    crm_lookup_node,
    dispatch_sync_node,
    document_generate_node,
    followup_schedule_node,
    hitl_wait_node,
    intake_classify_node,
    knowledge_retrieval_node,
    lead_qualification_node,
    policy_eval_node,
    research_enrichment_node,
    response_generator_node,
)
from agents.nodes.hitl_wait import ApprovalPersister
from agents.state import AgentState
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer, get_tracer
from backend.app.repositories.audit import ExecutionAuditLogRepository
from memory.service import MemoryService
from rag.retriever import HybridRetriever

logger = get_logger(__name__)

# Authoritative node list matching CLAUDE.md §5.1 and OCC frontend visualization
GRAPH_NODES: list[str] = [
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

# Authoritative transition edges matching CLAUDE.md §5.1
GRAPH_EDGES: list[tuple[str, str]] = [
    ("__start__", "intake_classify"),
    ("intake_classify", "research_enrichment"),
    ("intake_classify", "audit_close"),
    ("research_enrichment", "crm_lookup"),
    ("crm_lookup", "knowledge_retrieval"),
    ("knowledge_retrieval", "lead_qualification"),
    ("lead_qualification", "response_generator"),
    ("response_generator", "document_generate"),
    ("document_generate", "policy_eval"),
    ("policy_eval", "hitl_wait"),
    ("policy_eval", "dispatch_sync"),
    ("hitl_wait", "dispatch_sync"),
    ("hitl_wait", "audit_close"),
    ("dispatch_sync", "followup_schedule"),
    ("followup_schedule", "audit_close"),
    ("audit_close", "__end__"),
]


# --- Deterministic Conditional Routing Functions ---


def route_intake(state: AgentState) -> str:
    """Evaluate intake classification to route spam directly to archival or proceed to research."""
    if state.get("is_spam") or state.get("workflow_status") == "ARCHIVED_SPAM":
        return "audit_close"
    return "research_enrichment"


def route_policy_eval(state: AgentState) -> str:
    """Evaluate deterministic HITL gate triggers to pause for human approval or proceed autonomously."""
    if state.get("requires_hitl") is True:
        return "hitl_wait"
    return "dispatch_sync"


def route_hitl_wait(state: AgentState) -> str:
    """Evaluate human review decision: proceed to dispatch on approval/modification, or audit close on rejection."""
    hitl_status = str(state.get("hitl_status") or "").upper()
    workflow_status = str(state.get("workflow_status") or "").upper()

    if hitl_status == "REJECTED" or workflow_status == "REJECTED":
        return "audit_close"
    return "dispatch_sync"


# --- Graph Builder ---


def build_graph(
    checkpointer: BaseCheckpointSaver | None = None,
    interrupt_before: Sequence[str] | None = None,
    memory_service: MemoryService | None = None,
    audit_repo: ExecutionAuditLogRepository | None = None,
    llm: BaseChatModel | None = None,
    retriever: HybridRetriever | None = None,
    crm_adapter: Any | None = None,
    calendar_adapter: Any | None = None,
    email_adapter: Any | None = None,
    storage_dir: Path | str | None = None,
    tracer: NodeTracer | None = None,
    approval_persister: ApprovalPersister | None = None,
) -> CompiledStateGraph:
    """Construct, wire, and compile the 12-node NEXORA LangGraph StateGraph.

    Args:
        checkpointer: LangGraph checkpointer (RedisSaver, MemorySaver).
            Defaults to in-memory MemorySaver if omitted to guarantee durable
            interruption boundaries in all environments.
        interrupt_before: List of node names to interrupt before.
            Defaults to ["hitl_wait"] for Human-in-the-Loop review gates.
        memory_service: Optional MemoryService for cross-tier memory updates.
        audit_repo: Optional ExecutionAuditLogRepository for append-only audit persistence.
        llm: Optional BaseChatModel override for fake/cloud LLM providers.
        retriever: Optional HybridRetriever for hybrid RAG search.
        crm_adapter: Optional Salesforce CRM adapter for lead deduplication & sync.
        calendar_adapter: Optional Google Calendar adapter for event scheduling.
        email_adapter: Optional Email Gateway adapter for outbound dispatch.
        storage_dir: Optional filesystem directory for briefing packet PDFs.
        tracer: Optional NodeTracer for telemetry lifecycle and transition event persistence (F19).

    Returns:
        CompiledStateGraph ready for execution (`ainvoke`, `astream`, `invoke`).
    """
    effective_checkpointer = checkpointer if checkpointer is not None else MemorySaver()
    effective_interrupt_before = (
        list(interrupt_before) if interrupt_before is not None else ["hitl_wait"]
    )
    effective_tracer = tracer if tracer is not None else get_tracer()

    workflow = StateGraph(AgentState)

    # 1. Define Node Wrappers with Injected Dependencies
    async def _intake_classify(state: AgentState) -> dict[str, Any]:
        return await intake_classify_node(state=state, llm=llm, tracer=effective_tracer)

    async def _research_enrichment(state: AgentState) -> dict[str, Any]:
        return await research_enrichment_node(
            state=state,
            llm=llm,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _crm_lookup(state: AgentState) -> dict[str, Any]:
        return await crm_lookup_node(
            state=state,
            crm_adapter=crm_adapter,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _knowledge_retrieval(state: AgentState) -> dict[str, Any]:
        return await knowledge_retrieval_node(
            state=state,
            retriever=retriever,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _lead_qualification(state: AgentState) -> dict[str, Any]:
        return await lead_qualification_node(
            state=state,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _response_generator(state: AgentState) -> dict[str, Any]:
        return await response_generator_node(
            state=state,
            llm=llm,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _document_generate(state: AgentState) -> dict[str, Any]:
        return await document_generate_node(
            state=state,
            storage_dir=storage_dir,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _policy_eval(state: AgentState) -> dict[str, Any]:
        return await policy_eval_node(
            state=state,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _hitl_wait(state: AgentState) -> dict[str, Any]:
        return await hitl_wait_node(
            state=state,
            memory_service=memory_service,
            approval_persister=approval_persister,
            tracer=effective_tracer,
        )

    async def _dispatch_sync(state: AgentState) -> dict[str, Any]:
        return await dispatch_sync_node(
            state=state,
            email_adapter=email_adapter,
            calendar_adapter=calendar_adapter,
            crm_adapter=crm_adapter,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _followup_schedule(state: AgentState) -> dict[str, Any]:
        return await followup_schedule_node(
            state=state,
            memory_service=memory_service,
            tracer=effective_tracer,
        )

    async def _audit_close(state: AgentState) -> dict[str, Any]:
        return await audit_close_node(
            state=state,
            memory_service=memory_service,
            audit_repo=audit_repo,
            tracer=effective_tracer,
        )

    # 2. Register all 12 nodes
    workflow.add_node("intake_classify", _intake_classify)
    workflow.add_node("research_enrichment", _research_enrichment)
    workflow.add_node("crm_lookup", _crm_lookup)
    workflow.add_node("knowledge_retrieval", _knowledge_retrieval)
    workflow.add_node("lead_qualification", _lead_qualification)
    workflow.add_node("response_generator", _response_generator)
    workflow.add_node("document_generate", _document_generate)
    workflow.add_node("policy_eval", _policy_eval)
    workflow.add_node("hitl_wait", _hitl_wait)
    workflow.add_node("dispatch_sync", _dispatch_sync)
    workflow.add_node("followup_schedule", _followup_schedule)
    workflow.add_node("audit_close", _audit_close)

    # 3. Add Edges
    # Entrypoint
    workflow.add_edge(START, "intake_classify")

    # Conditional Spam Gate from intake_classify
    workflow.add_conditional_edges(
        "intake_classify",
        route_intake,
        {
            "research_enrichment": "research_enrichment",
            "audit_close": "audit_close",
        },
    )

    # Linear Enrichment and Analysis pipeline
    workflow.add_edge("research_enrichment", "crm_lookup")
    workflow.add_edge("crm_lookup", "knowledge_retrieval")
    workflow.add_edge("knowledge_retrieval", "lead_qualification")
    workflow.add_edge("lead_qualification", "response_generator")
    workflow.add_edge("response_generator", "document_generate")
    workflow.add_edge("document_generate", "policy_eval")

    # Conditional HITL Gate from policy_eval
    workflow.add_conditional_edges(
        "policy_eval",
        route_policy_eval,
        {
            "hitl_wait": "hitl_wait",
            "dispatch_sync": "dispatch_sync",
        },
    )

    # Resumption Edge from hitl_wait
    workflow.add_conditional_edges(
        "hitl_wait",
        route_hitl_wait,
        {
            "dispatch_sync": "dispatch_sync",
            "audit_close": "audit_close",
        },
    )

    # Downstream execution & closure
    workflow.add_edge("dispatch_sync", "followup_schedule")
    workflow.add_edge("followup_schedule", "audit_close")
    workflow.add_edge("audit_close", END)

    # 4. Compile with checkpointer and interruption boundary
    compiled_graph = workflow.compile(
        checkpointer=effective_checkpointer,
        interrupt_before=effective_interrupt_before,
    )

    logger.info(
        "Successfully compiled NEXORA LangGraph StateGraph",
        extra={
            "nodes_count": len(GRAPH_NODES),
            "checkpointer": type(effective_checkpointer).__name__,
            "interrupt_before": effective_interrupt_before,
        },
    )

    return compiled_graph
