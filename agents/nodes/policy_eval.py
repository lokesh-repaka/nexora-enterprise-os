"""Policy evaluation and HITL governance specialist node (Phase 9 Task P9-8, Supervisor).

Proves:
- F10: Evaluate all mandatory Human-in-the-Loop policy triggers deterministically:
  1. Deal size > $25,000.00
  2. Custom discount requested
  3. Customer sentiment == "FRUSTRATED" / negative
  4. Urgency == "P1_CRITICAL"
  5. Overall LLM confidence score < 0.90
  6. KNOWLEDGE_GAP detected in state
- Zero LLM Math & Immutable Governance: HITL decisions cannot be bypassed by prompts.
- F18: Cache HITL policy evaluation in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from decimal import Decimal
from typing import Any

from agents.rules import evaluate_hitl_triggers
from agents.state import AgentState
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService

logger = get_logger(__name__)


async def policy_eval_node(
    state: AgentState,
    memory_service: MemoryService | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute policy_eval specialist node (Supervisor).

    Evaluates mandatory deterministic policy triggers via evaluate_hitl_triggers()
    from agents/rules.py. If any gate condition matches, sets requires_hitl=True,
    records explicit trigger reasons, and marks hitl_status='PENDING'. If all
    checks pass cleanly, marks hitl_status='AUTO_BYPASS'.
    """
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="policy_eval",
        agent_name="Supervisor",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing policy_eval node",
            extra={"task_id": task_id, "node": "policy_eval"},
        )

        estimated_acv = state.get("estimated_acv")
        if estimated_acv is None:
            deal_val: Decimal = Decimal("0.00")
        elif isinstance(estimated_acv, Decimal):
            deal_val = estimated_acv
        else:
            deal_val = Decimal(str(estimated_acv))

        # Check for discount request in inbound email or intent
        inbound = dict(state.get("inbound_email") or {})
        email_body = str(inbound.get("body") or "").lower()
        custom_discount_requested = bool(
            "discount" in email_body
            or "cheaper" in email_body
            or "concession" in email_body
            or "special price" in email_body
        )

        sentiment = state.get("sentiment")
        urgency = state.get("urgency")
        confidence_score = state.get("response_confidence")
        if confidence_score is None:
            confidence_score = state.get("retrieval_confidence")

        knowledge_gap_detected = bool(state.get("knowledge_gap", False))

        # 1. Deterministic evaluation via rules.py
        eval_result = evaluate_hitl_triggers(
            estimated_deal_value=deal_val,
            custom_discount_requested=custom_discount_requested,
            sentiment=sentiment,
            urgency=urgency,
            confidence_score=confidence_score,
            knowledge_gap_detected=knowledge_gap_detected,
        )

        requires_hitl = eval_result.hitl_required
        hitl_reasons = eval_result.reasons
        hitl_status = "PENDING" if requires_hitl else "AUTO_BYPASS"

        if requires_hitl:
            span.record_hitl_paused(
                deal_size=float(deal_val),
                reason=f"HITL triggers: {', '.join(hitl_reasons)}",
                payload={"hitl_reasons": hitl_reasons, "deal_size": float(deal_val)},
            )

        # 2. Cache in Working Memory (F18)
        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=state.get("session_id"),
                        current_node="policy_eval",
                    )
                working_state.current_node = "policy_eval"
                working_state.scratchpad["policy_eval"] = {
                    "requires_hitl": requires_hitl,
                    "hitl_reasons": hitl_reasons,
                    "hitl_status": hitl_status,
                }
                await memory_service.set_working_state(working_state)
            except (ValueError, TypeError, RuntimeError) as mem_exc:
                logger.error(
                    f"Failed to persist working memory during policy_eval: {mem_exc}",
                    extra={"task_id": task_id},
                )

        output_result = {
            "current_node": "policy_eval",
            "node_history": state.get("node_history", []) + ["policy_eval"],
            "requires_hitl": requires_hitl,
            "hitl_reasons": hitl_reasons,
            "hitl_status": hitl_status,
        }
        span.set_output(output_result)
        return output_result
