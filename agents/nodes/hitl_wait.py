"""Human-in-the-Loop review wait specialist node (Phase 10/11 Task P11-2, Supervisor).

Proves:
- F11: Durable interruption checkpoint boundary for human review, idempotent persistence
  to hitl_approval_queue via injected service persister, and real-time HITL_PAUSED SSE push.
- F18: Checkpoint preservation and working memory state tracking.
- F19: Telemetry node tracing and span recording.
"""

from collections.abc import Callable, Coroutine
from decimal import Decimal, InvalidOperation
from typing import Any

from agents.state import AgentState
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService

logger = get_logger(__name__)

ApprovalPersister = Callable[[AgentState], Coroutine[Any, Any, str | None]]

_RESOLVED_HITL_STATUSES: frozenset[str] = frozenset(
    {"APPROVED", "MODIFIED", "REJECTED"}
)


def _extract_decimal_acv(state: AgentState) -> Decimal:
    """Safely extract Decimal ACV from AgentState without float drift."""
    raw = state.get("estimated_acv")
    if isinstance(raw, Decimal):
        return raw
    if raw is None:
        return Decimal("0.00")
    try:
        return Decimal(str(raw))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0.00")


async def hitl_wait_node(
    state: AgentState,
    memory_service: MemoryService | None = None,
    approval_persister: ApprovalPersister | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute hitl_wait specialist supervisor node.

    Handles both phases of the Human-in-the-Loop interrupt boundary:
    1. Entering HITL Wait (`hitl_status == "PENDING"`):
       - Persists a PENDING review item into `hitl_approval_queue` via `approval_persister`.
       - Emits a real-time `HITL_PAUSED` SSE telemetry event to the Operations Control Center.
       - Sets `workflow_status = "PAUSED_HITL"` and caches state in working memory.
    2. Resuming After Human Decision (`hitl_status in {"APPROVED", "MODIFIED", "REJECTED"}`):
       - Preserves human disposition and optional `human_edited_draft` override.
       - Transitions cleanly downstream (`dispatch_sync` for APPROVED/MODIFIED, `audit_close` for REJECTED).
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
        hitl_status = str(state.get("hitl_status") or "PENDING").upper()
        hitl_queue_id: str | None = state.get("hitl_queue_id")
        is_resuming = hitl_status in _RESOLVED_HITL_STATUSES

        if not is_resuming:
            # Entering HITL pause boundary: persist queue record and push SSE notification
            if approval_persister is not None and not hitl_queue_id:
                try:
                    hitl_queue_id = await approval_persister(state)
                except (RuntimeError, ValueError, TypeError, OSError) as exc:
                    logger.warning(
                        f"Failed to persist HITL approval queue item: {exc}",
                        extra={"task_id": task_id},
                    )

            deal_val = _extract_decimal_acv(state)
            hitl_reasons = list(state.get("hitl_reasons") or [])
            reason_summary = (
                "; ".join(hitl_reasons)
                if hitl_reasons
                else "Human operator approval required"
            )
            span.record_hitl_paused(
                deal_size=f"{deal_val:.2f}",
                reason=reason_summary,
                payload={
                    "hitl_queue_id": hitl_queue_id,
                    "deal_size": f"{deal_val:.2f}",
                    "hitl_reasons": hitl_reasons,
                },
            )
            workflow_status = "PAUSED_HITL"
            logger.info(
                "Workflow paused at hitl_wait for human operator review",
                extra={
                    "task_id": task_id,
                    "hitl_queue_id": hitl_queue_id,
                    "workflow_session_id": workflow_session_id,
                },
            )
        else:
            workflow_status = "REJECTED" if hitl_status == "REJECTED" else "RUNNING"
            logger.info(
                "Executing hitl_wait node following human review resumption",
                extra={
                    "task_id": task_id,
                    "hitl_status": hitl_status,
                    "hitl_queue_id": hitl_queue_id,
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
                    "hitl_queue_id": hitl_queue_id,
                    "has_human_edit": bool(state.get("human_edited_draft")),
                    "resumed": is_resuming,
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
            "hitl_queue_id": hitl_queue_id,
            "workflow_status": workflow_status,
        }

        span.set_output(output)
        return output
