"""Follow-up scheduling and re-engagement specialist node (Phase 9 Task P9-11, Follow-Up Agent).

Proves:
- F16: Schedule follow-up tasks and deadlines based on configurable FOLLOWUP_SILENCE_DAYS.
- F17: Re-engage stale leads after silence window; monitors open opportunities until closure.
- F18: Cache follow-up monitor schedule in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from agents.state import AgentState
from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService

logger = get_logger(__name__)

TERMINAL_LEAD_STAGES = {
    "Closed - Converted",
    "Closed - Lost",
    "Disqualified",
    "Archived",
}


def evaluate_stale_lead_reengagement(
    days_silent: int,
    silence_threshold_days: int = 3,
    lead_status: str = "Working - Contacted",
    prior_outreach_count: int = 1,
) -> dict[str, Any]:
    """Evaluate whether an open opportunity is stale and determine next re-engagement step (F17).

    Returns a decision dict with `should_reengage`, `action`, `cadence_step`, and `reason`.
    """
    if lead_status in TERMINAL_LEAD_STAGES:
        return {
            "should_reengage": False,
            "action": "TERMINAL_NOOP",
            "cadence_step": prior_outreach_count,
            "reason": f"Lead is in terminal stage: '{lead_status}'. No follow-up scheduled.",
        }

    if days_silent < silence_threshold_days:
        return {
            "should_reengage": False,
            "action": "AWAITING_SILENCE_WINDOW",
            "cadence_step": prior_outreach_count,
            "reason": (
                f"Lead is active within silence window ({days_silent}/{silence_threshold_days} days). "
                "Monitoring continues."
            ),
        }

    # Silence threshold reached or exceeded: trigger re-engagement cadence
    if prior_outreach_count <= 1:
        return {
            "should_reengage": True,
            "action": "DISPATCH_CHECKIN_1",
            "cadence_step": 2,
            "reason": f"Silence threshold of {silence_threshold_days} days reached. Queue Step 2 check-in.",
            "suggested_subject": "Following up on technical review & next steps",
        }
    elif prior_outreach_count == 2:
        return {
            "should_reengage": True,
            "action": "DISPATCH_CHECKIN_2",
            "cadence_step": 3,
            "reason": "Silence extended after first follow-up. Queue Step 3 case study & architecture collateral.",
            "suggested_subject": "Enterprise architecture case studies & technical overview",
        }
    else:
        return {
            "should_reengage": True,
            "action": "ESCALATE_AE_OUTREACH",
            "cadence_step": prior_outreach_count + 1,
            "reason": "Multi-touch silence reached. Escalate to assigned AE for direct telephone touch or closeout.",
            "suggested_subject": "Final follow-up regarding your inquiry with Nexora",
        }


async def followup_schedule_node(
    state: AgentState,
    memory_service: MemoryService | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute followup_schedule specialist node (Follow-Up Agent).

    Monitors open leads, schedules re-engagement tasks based on FOLLOWUP_SILENCE_DAYS,
    and determines stale lead re-engagement cadences. Emits telemetry span and updates
    working memory.
    """
    settings = get_settings()
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    silence_days = int(
        state.get("followup_silence_days") or settings.FOLLOWUP_SILENCE_DAYS
    )
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="followup_schedule",
        agent_name="Follow-Up Agent",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing followup_schedule node",
            extra={"task_id": task_id, "node": "followup_schedule"},
        )

        is_spam = bool(state.get("is_spam", False))
        lead_tier = state.get("lead_tier") or "UNQUALIFIED"
        calendar_event_id = state.get("calendar_event_id")
        email_sent = bool(state.get("email_sent", False))

        now_utc = datetime.now(timezone.utc)
        due_date = (now_utc + timedelta(days=silence_days)).strftime("%Y-%m-%d")

        # 1. Deterministic follow-up scheduling policy
        if is_spam:
            followup_scheduled = False
            followup_status = "SKIPPED_SPAM"
            scheduled_due_date = None
        elif lead_tier == "UNQUALIFIED":
            followup_scheduled = False
            followup_status = "SKIPPED_UNQUALIFIED"
            scheduled_due_date = None
        elif calendar_event_id:
            # Meeting is booked; follow-up monitors attendance and pre-meeting prep
            followup_scheduled = True
            followup_status = "SCHEDULED_PRE_MEETING"
            scheduled_due_date = due_date
        elif email_sent:
            # Outbound email was dispatched; follow-up monitors for prospect reply
            followup_scheduled = True
            followup_status = "ACTIVE_CADENCE"
            scheduled_due_date = due_date
        else:
            # Default fallback monitoring
            followup_scheduled = True
            followup_status = "MONITORING_OPEN_LEAD"
            scheduled_due_date = due_date

        # 2. Check for explicit stale re-engagement evaluation if days_silent provided in state
        days_silent = state.get(
            "days_silent"
        )  # Optional dynamic input for test/re-evaluation
        stale_eval: dict[str, Any] | None = None
        if days_silent is not None and isinstance(days_silent, int):
            stale_eval = evaluate_stale_lead_reengagement(
                days_silent=days_silent,
                silence_threshold_days=silence_days,
                lead_status="Working - Contacted",
                prior_outreach_count=int(state.get("prior_interactions_count", 1)),
            )
            if stale_eval.get("should_reengage"):
                followup_status = f"REENGAGE_{stale_eval.get('action')}"

        # 3. Cache in Working Memory (F18)
        followup_record: dict[str, Any] = {
            "followup_scheduled": followup_scheduled,
            "followup_due_date": scheduled_due_date,
            "followup_silence_days": silence_days,
            "followup_status": followup_status,
            "stale_evaluation": stale_eval,
            "scheduled_at": now_utc.isoformat(),
        }

        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=str(state.get("session_id") or "default_session"),
                        current_node="followup_schedule",
                    )
                working_state.scratchpad["followup_schedule"] = followup_record
                await memory_service.set_working_state(working_state)
                logger.info(
                    "Cached followup_schedule in working memory scratchpad",
                    extra={"task_id": task_id, "status": followup_status},
                )
            except (RuntimeError, ValueError, TypeError, OSError) as mem_exc:
                logger.warning(
                    f"Failed to cache followup_schedule in working memory: {mem_exc}",
                    extra={"task_id": task_id},
                )

        history = list(state.get("node_history") or [])
        if "followup_schedule" not in history:
            history.append("followup_schedule")

        output_result = {
            "followup_scheduled": followup_scheduled,
            "followup_due_date": scheduled_due_date,
            "followup_silence_days": silence_days,
            "followup_status": followup_status,
            "current_node": "followup_schedule",
            "node_history": history,
        }
        span.set_output(output_result)
        return output_result
