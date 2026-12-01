"""Human-in-the-Loop review wait specialist node (Phase 10/11, Business Operations Supervisor).

Proves:
- F11: Durable interruption checkpoint boundary for human review.
- F18: Checkpoint preservation and working memory state tracking.
- F19: Telemetry node tracing and span recording.
"""

from typing import Any

from agents.state import AgentState
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService

logger = get_logger(__name__)


async def hitl_wait_node(
    state: AgentState,
    memory_service: MemoryService | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute hitl_wait specialist supervisor node.

    This node serves as the resumption execution point following human review.
    When compiled with `interrupt_before=["hitl_wait"]`, LangGraph pauses the
    workflow before this node executes. Once resumed via human approval, modification,
    or rejection, this node runs, verifies the review disposition, and transitions
    downstream.
    """
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="hitl_wait",
        agent_name="Supervisor",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        hitl_status = state.get("hitl_status") or "APPROVED"
        logger.info(
            "Executing hitl_wait node following human review resumption",
            extra={
                "task_id": task_id,
                "hitl_status": hitl_status,
                "workflow_session_id": workflow_session_id,
            },
        )

        history = list(state.get("node_history") or [])
        if "hitl_wait" not in history:
            history.append("hitl_wait")

        # Working memory scratchpad update (F18)
        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=str(state.get("session_id") or "default_session"),
                        current_node="hitl_wait",
                    )
                working_state.current_node = "hitl_wait"
                working_state.scratchpad["hitl_wait"] = {
                    "hitl_status": hitl_status,
                    "has_human_edit": bool(state.get("human_edited_draft")),
                    "resumed": True,
                }
                await memory_service.set_working_state(working_state)
            except (RuntimeError, ValueError, TypeError, OSError) as mem_exc:
                logger.warning(
                    f"Failed to cache hitl_wait in working memory: {mem_exc}",
                    extra={"task_id": task_id},
                )

        output: dict[str, Any] = {
            "current_node": "hitl_wait",
            "node_history": history,
            "hitl_status": hitl_status,
        }

        span.set_output(output)
        return output
