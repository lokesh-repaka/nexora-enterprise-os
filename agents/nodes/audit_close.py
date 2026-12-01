"""Audit and close specialist node (Phase 9 Task P9-12, Business Operations Supervisor).

Proves:
- F18: Write episodic memory record containing inquiry summary, actions taken,
  human edits applied, and outcome to PostgreSQL/in-memory store.
- F18: Update rolling long-term account dossier with relationship history and tech stack.
- F19: Emit final WORKFLOW_COMPLETE audit log event and record immutable audit trace.
- Sets workflow_status to COMPLETED (or ARCHIVED_SPAM / FAILED) and sets completed_at timestamp.
- F19: Telemetry node tracing and span recording.
"""

import uuid
from datetime import datetime, timezone
from typing import Any

from agents.state import AgentState
from backend.app.core.logging import get_logger, get_trace_id
from backend.app.core.observability import (
    NodeTracer,
    WorkflowEvent,
    WorkflowEventType,
)
from backend.app.core.observability import (
    tracer as default_tracer,
)
from backend.app.repositories.audit import ExecutionAuditLogRepository
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService

logger = get_logger(__name__)


def _derive_actions_taken(state: AgentState) -> list[dict[str, Any]]:
    """Derive comprehensive list of actions executed throughout the workflow."""
    action_names: list[str] = []
    if state.get("is_spam"):
        return [{"action": "ARCHIVED_SPAM"}]

    if state.get("sender_role") or state.get("intent"):
        action_names.append("INTAKE_CLASSIFIED")
    if state.get("headcount") or state.get("industry") or state.get("research_summary"):
        action_names.append("RESEARCH_ENRICHED")
    if state.get("crm_lead_id") or state.get("crm_account_id"):
        action_names.append("CRM_SYNCED")
    if state.get("citations"):
        action_names.append("KNOWLEDGE_RETRIEVED")
    if state.get("icp_score", 0.0) > 0.0:
        action_names.append("LEAD_QUALIFIED")
    if state.get("draft_response"):
        action_names.append("RESPONSE_GENERATED")
    if state.get("briefing_packet_url"):
        action_names.append("BRIEFING_PACKET_GENERATED")
    if state.get("requires_hitl") is not None:
        action_names.append("POLICY_EVALUATED")
    if state.get("email_sent"):
        action_names.append("EMAIL_DISPATCHED")
    if state.get("calendar_event_id"):
        action_names.append("CALENDAR_BOOKED")
    if state.get("followup_scheduled"):
        action_names.append("FOLLOWUP_SCHEDULED")

    names = action_names or ["WORKFLOW_EXECUTED"]
    return [{"action": name} for name in names]


async def audit_close_node(
    state: AgentState,
    memory_service: MemoryService | None = None,
    audit_repo: ExecutionAuditLogRepository | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute audit_close specialist node (Business Operations Supervisor).

    Writes episodic memory record, updates long-term account dossier, emits
    final WORKFLOW_COMPLETE telemetry event, sets workflow_status to COMPLETED
    (or ARCHIVED_SPAM), and records completed_at timestamp.
    """
    task_id = state.get("task_id", "unknown_task")
    raw_ws_id = state.get("workflow_session_id")
    workflow_session_id = str(raw_ws_id) if raw_ws_id is not None else None
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="audit_close",
        agent_name="Supervisor",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing audit_close node",
            extra={"task_id": task_id, "node": "audit_close"},
        )

        now_utc = datetime.now(timezone.utc)
        completed_at = now_utc.isoformat()

        # 1. Determine final workflow status
        is_spam = bool(state.get("is_spam", False))
        existing_status = state.get("workflow_status")

        if is_spam:
            final_status = "ARCHIVED_SPAM"
        elif existing_status in {"FAILED", "REJECTED"}:
            final_status = existing_status
        else:
            final_status = "COMPLETED"

        # 2. Derive domain and inquiry context
        domain = str(
            state.get("sender_domain") or state.get("company_domain") or "unknown.com"
        )
        inbound = dict(state.get("inbound_email") or {})
        subject = str(inbound.get("subject") or "Inquiry")
        intent = str(state.get("intent") or "GENERAL_INQUIRY")
        inquiry_summary = f"[{intent}] {subject} ({domain})"

        actions = _derive_actions_taken(state)

        # Citations resolution
        raw_citations = state.get("used_citations")
        if not raw_citations:
            citations_list = state.get("citations") or []
            raw_citations = [
                c.citation_token if hasattr(c, "citation_token") else str(c)
                for c in citations_list
            ]

        # 3. Write Episodic Memory Record (F18)
        mem_svc = memory_service or MemoryService()
        human_edits = (
            {"edited": True, "draft": state["human_edited_draft"]}
            if state.get("human_edited_draft")
            else None
        )
        episodic_record = await mem_svc.update_episodic(
            task_id=task_id,
            account_domain=domain,
            inquiry_summary=inquiry_summary,
            actions_taken=actions,
            human_edits_applied=human_edits,
            outcome=final_status,
            account_id=state.get("crm_account_id"),
            citations_used=raw_citations,
            sentiment=state.get("sentiment"),
            workflow_session_id=workflow_session_id,
        )
        episodic_record_id = episodic_record.id

        # 4. Update Long-Term Account Dossier (F18)
        account_dossier_updated = False
        if not is_spam and domain and domain != "unknown.com":
            try:
                headcount = state.get("headcount")
                headcount_range = state.get("headcount_range") or (
                    f"{headcount} employees" if headcount else None
                )
                dossier_note = (
                    f"Workflow concluded on {now_utc.strftime('%Y-%m-%d')}: "
                    f"Status={final_status}, Tier={state.get('lead_tier')}, "
                    f"ACV={state.get('estimated_acv')}, MeetingBooked={bool(state.get('calendar_event_id'))}"
                )
                await mem_svc.update_long_term(
                    domain=domain,
                    company_name=state.get("company_name"),
                    industry=state.get("industry"),
                    headcount_range=headcount_range,
                    tier=state.get("lead_tier"),
                    assigned_ae_id=state.get("assigned_ae_id"),
                    sentiment=state.get("sentiment"),
                    preferred_tech_stack=state.get("tech_stack"),
                    interaction_note=dossier_note,
                    summary=state.get("research_summary"),
                    explicit_permission=True,
                )
                account_dossier_updated = True
                logger.info(
                    "Updated long-term account dossier successfully",
                    extra={"task_id": task_id, "domain": domain},
                )
            except (RuntimeError, ValueError, TypeError, OSError) as d_exc:
                logger.warning(
                    f"Failed to update long-term account dossier: {d_exc}",
                    extra={"task_id": task_id, "domain": domain},
                )

        # 5. Emit Final Audit Log Event (F19)
        active_trace = get_trace_id() or str(uuid.uuid4())
        audit_payload: dict[str, Any] = {
            "workflow_status": final_status,
            "episodic_record_id": episodic_record_id,
            "account_dossier_updated": account_dossier_updated,
            "actions_executed": actions,
            "email_sent": bool(state.get("email_sent", False)),
            "calendar_event_id": state.get("calendar_event_id"),
            "completed_at": completed_at,
        }

        audit_event = WorkflowEvent(
            event_type=WorkflowEventType.WORKFLOW_COMPLETE,
            task_id=task_id,
            workflow_session_id=workflow_session_id,
            trace_id=active_trace,
            node="audit_close",
            agent="Supervisor",
            payload=audit_payload,
        )
        await active_tracer.safe_write(audit_event)
        audit_log_id = audit_event.event_id

        # If optional database repository is provided, persist to execution_audit_logs table
        if audit_repo is not None:
            try:
                ws_uuid = (
                    uuid.UUID(workflow_session_id) if workflow_session_id else None
                )
                await audit_repo.append(
                    task_id=task_id,
                    node_name="audit_close",
                    agent_name="Supervisor",
                    tool_called=None,
                    input_payload={"task_id": task_id, "status": final_status},
                    output_payload=audit_payload,
                    trace_id=active_trace,
                    workflow_session_id=ws_uuid,
                )
            except (RuntimeError, ValueError, TypeError, OSError) as repo_exc:
                logger.warning(
                    f"Failed to append audit log to repository: {repo_exc}",
                    extra={"task_id": task_id},
                )

        # 6. Cache in Working Memory (F18)
        close_record: dict[str, Any] = {
            "workflow_status": final_status,
            "episodic_record_id": episodic_record_id,
            "account_dossier_updated": account_dossier_updated,
            "audit_log_id": audit_log_id,
            "completed_at": completed_at,
        }

        try:
            working_state = await mem_svc.get_working_state(task_id)
            if working_state is None:
                working_state = WorkingMemoryState(
                    task_id=task_id,
                    session_id=str(state.get("session_id") or "default_session"),
                    current_node="audit_close",
                )
            working_state.scratchpad["audit_close"] = close_record
            await mem_svc.set_working_state(working_state)
        except (RuntimeError, ValueError, TypeError, OSError) as mem_exc:
            logger.warning(
                f"Failed to cache audit_close in working memory: {mem_exc}",
                extra={"task_id": task_id},
            )

        history = list(state.get("node_history") or [])
        if "audit_close" not in history:
            history.append("audit_close")

        output_result = {
            "workflow_status": final_status,
            "episodic_record_id": episodic_record_id,
            "account_dossier_updated": account_dossier_updated,
            "audit_log_id": audit_log_id,
            "completed_at": completed_at,
            "current_node": "audit_close",
            "node_history": history,
        }
        span.set_output(output_result)
        return output_result
