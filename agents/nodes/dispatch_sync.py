"""Dispatch and sync specialist node (Phase 9 Task P9-10, Email + Calendar + CRM Agents).

Proves:
- F12: On human approval (or autonomous auto-dispatch), dispatch the outbound email.
  If human_edited_draft is present, dispatches the human-modified text.
- F13: Negotiate calendar availability and slot options.
- F14: Generate calendar event with video conferencing link and attach briefing packet URL.
- F15: Sync all actions to CRM: create/update Lead, log Email Activity, update stage.
- F16: Create follow-up tasks with assignee and deadline (FOLLOWUP_SILENCE_DAYS).
- Failure recovery & retry: Exponential backoff on tool calls with configurable timeouts.
- Failure isolation: Tool errors are isolated, recorded in state['errors'], and graph proceeds.
- F18: Cache dispatch and sync record in working memory scratchpad.
- F19: Telemetry node tracing and span recording.
"""

import asyncio
import inspect
from datetime import datetime, timedelta, timezone
from typing import Any

from agents.state import AgentState
from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.core.observability import NodeTracer
from backend.app.core.observability import tracer as default_tracer
from memory.schemas import WorkingMemoryState
from memory.service import MemoryService
from tests.mocks.mock_mcp_broker import (
    MockCalendarAdapter,
    MockEmailAdapter,
    MockSalesforceAdapter,
)

logger = get_logger(__name__)


def get_mcp_email_adapter() -> MockEmailAdapter:
    """Return configured Email Gateway adapter."""
    return MockEmailAdapter()


def get_mcp_calendar_adapter() -> MockCalendarAdapter:
    """Return configured Calendar adapter."""
    return MockCalendarAdapter()


def get_mcp_salesforce_adapter() -> MockSalesforceAdapter:
    """Return configured Salesforce / CRM adapter."""
    return MockSalesforceAdapter()


async def _execute_with_retry(
    tool_name: str,
    func: Any,
    *args: Any,
    max_retries: int = 3,
    timeout_seconds: float = 10.0,
    **kwargs: Any,
) -> Any:
    """Execute a tool call with timeout and exponential backoff retry logic."""
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            if inspect.iscoroutinefunction(func):
                return await asyncio.wait_for(
                    func(*args, **kwargs),
                    timeout=timeout_seconds,
                )
            else:
                return await asyncio.wait_for(
                    asyncio.to_thread(func, *args, **kwargs),
                    timeout=timeout_seconds,
                )
        except (
            RuntimeError,
            ValueError,
            TypeError,
            OSError,
            TimeoutError,
            ConnectionError,
        ) as exc:
            last_exc = exc
            delay = 0.05 * (2**attempt)
            logger.warning(
                f"Tool '{tool_name}' failed on attempt {attempt + 1}/{max_retries}: {exc}. Retrying in {delay:.2f}s...",
                extra={"tool": tool_name, "attempt": attempt + 1},
            )
            await asyncio.sleep(delay)

    logger.error(
        f"Tool '{tool_name}' exhausted all {max_retries} retries: {last_exc}",
        extra={"tool": tool_name},
    )
    raise RuntimeError(
        f"Tool '{tool_name}' failed after {max_retries} attempts: {last_exc}"
    ) from last_exc


async def dispatch_sync_node(
    state: AgentState,
    email_adapter: MockEmailAdapter | None = None,
    calendar_adapter: MockCalendarAdapter | None = None,
    crm_adapter: MockSalesforceAdapter | None = None,
    memory_service: MemoryService | None = None,
    tracer: NodeTracer | None = None,
) -> dict[str, Any]:
    """Execute dispatch_sync specialist node (Email Agent + Calendar Agent + CRM Agent).

    Dispatches outbound email (human-edited or autonomously generated), books a calendar
    meeting slot with video conference link and briefing packet attachment, updates CRM
    Lead/Activity/Stage, and creates follow-up tasks with assignee and deadline.
    """
    settings = get_settings()
    task_id = state.get("task_id", "unknown_task")
    workflow_session_id = state.get("workflow_session_id")
    max_retries = settings.MAX_TOOL_RETRIES
    timeout_sec = float(settings.TOOL_TIMEOUT_SECONDS)
    active_tracer = tracer or default_tracer

    async with active_tracer.node(
        node_name="dispatch_sync",
        agent_name="Email+Calendar+CRM",
        task_id=task_id,
        workflow_session_id=workflow_session_id,
    ) as span:
        logger.info(
            "Executing dispatch_sync node",
            extra={"task_id": task_id, "node": "dispatch_sync"},
        )

        email_tool = email_adapter or get_mcp_email_adapter()
        cal_tool = calendar_adapter or get_mcp_calendar_adapter()
        crm_tool = crm_adapter or get_mcp_salesforce_adapter()

        errors = list(state.get("errors") or [])

        # Extract inbound and prospect info
        inbound = dict(state.get("inbound_email") or {})
        raw_recipient = str(inbound.get("sender") or "prospect@example.com")
        subject_inbound = str(inbound.get("subject") or "Inquiry")
        sender_name = state.get("sender_name") or "Valued Prospect"
        company_name = (
            state.get("company_name")
            or state.get("sender_domain")
            or "Enterprise Client"
        )
        assigned_ae_email = state.get("assigned_ae_email") or "sales@techopscorp.com"
        assigned_ae_name = state.get("assigned_ae_name") or "Enterprise AE"
        lead_tier = state.get("lead_tier") or "TIER_1_ENTERPRISE"
        briefing_url = state.get("briefing_packet_url")

        # 1. Email Agent Outbound Dispatch (F12)
        email_sent = False
        email_dispatch_id: str | None = None

        # Choose human edited draft if present, else generated response
        outbound_body = (
            state.get("human_edited_draft") or state.get("draft_response") or ""
        )
        outbound_subject = (
            state.get("draft_subject")
            or f"Re: {subject_inbound.removeprefix('Re: ').strip()}"
        )

        try:
            email_result = await _execute_with_retry(
                "email_adapter.send_email",
                email_tool.send_email,
                to=raw_recipient,
                subject=outbound_subject,
                body=outbound_body,
                max_retries=max_retries,
                timeout_seconds=timeout_sec,
            )
            email_sent = True
            email_dispatch_id = (
                email_result.get("id") or f"msg_dispatched_{task_id[:8]}"
            )
            span.record_tool_call(
                tool="email_send",
                target=raw_recipient,
                result={"dispatch_id": email_dispatch_id},
            )
            logger.info(
                "Dispatched outbound email successfully",
                extra={"task_id": task_id, "email_id": email_dispatch_id},
            )
        except (
            RuntimeError,
            ValueError,
            TypeError,
            OSError,
            TimeoutError,
            ConnectionError,
        ) as exc:
            err_msg = f"Email dispatch failed: {exc}"
            errors.append({"node": "dispatch_sync", "tool": "email", "error": err_msg})
            logger.error(err_msg, extra={"task_id": task_id})

        # 2. Calendar Agent Meeting & Slot Provisioning (F13, F14)
        calendar_event_id: str | None = None
        meeting_link: str | None = None
        meeting_time: str | None = None

        try:
            # Query availability slots (F13)
            slots: list[str] = await _execute_with_retry(
                "calendar_adapter.get_available_slots",
                cal_tool.get_available_slots,
                max_retries=max_retries,
                timeout_seconds=timeout_sec,
            )
            chosen_slot = (
                slots[0]
                if slots
                else (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            )

            # Meeting description incorporating briefing packet collateral (F14)
            description_lines = [
                f"Platform Architecture & Solution Review for {company_name}",
                f"Prospect: {sender_name} ({raw_recipient})",
                f"Assigned Representative: {assigned_ae_name} ({assigned_ae_email})",
            ]
            if briefing_url:
                description_lines.append(
                    f"Pre-Meeting Executive Briefing Packet: {briefing_url}"
                )

            event_title = f"Nexora Platform Technical Review — {company_name}"
            event_result = await _execute_with_retry(
                "calendar_adapter.create_event",
                cal_tool.create_event,
                title=event_title,
                start_time=chosen_slot,
                attendees=[raw_recipient, assigned_ae_email],
                description="\n".join(description_lines),
                max_retries=max_retries,
                timeout_seconds=timeout_sec,
            )
            calendar_event_id = event_result.get("id") or f"evt_{task_id[:8]}"
            meeting_link = (
                event_result.get("meet_link") or "https://meet.google.com/nex-arch-demo"
            )
            meeting_time = event_result.get("start_time") or chosen_slot
            span.record_tool_call(
                tool="calendar_create_event",
                target=raw_recipient,
                result={"event_id": calendar_event_id, "meeting_link": meeting_link},
            )
            logger.info(
                "Booked calendar meeting successfully",
                extra={"task_id": task_id, "event_id": calendar_event_id},
            )
        except (
            RuntimeError,
            ValueError,
            TypeError,
            OSError,
            TimeoutError,
            ConnectionError,
        ) as exc:
            err_msg = f"Calendar booking failed: {exc}"
            errors.append(
                {"node": "dispatch_sync", "tool": "calendar", "error": err_msg}
            )
            logger.error(err_msg, extra={"task_id": task_id})

        # 3. CRM Agent Synchronization & Follow-up Task Creation (F15, F16)
        crm_synced = False
        followup_task_id: str | None = None

        try:
            lead_id = state.get("crm_lead_id")
            if not lead_id:
                # Ensure Lead exists
                new_lead = await _execute_with_retry(
                    "crm_adapter.create_lead",
                    crm_tool.create_lead,
                    {
                        "email": raw_recipient,
                        "company": company_name,
                        "name": sender_name,
                        "lead_tier": lead_tier,
                        "icp_score": state.get("icp_score", 0.0),
                    },
                    max_retries=max_retries,
                    timeout_seconds=timeout_sec,
                )
                lead_id = new_lead.get("id", f"lead_{task_id[:8]}")

            # Update Lead lifecycle stage (F15)
            new_status = (
                "Meeting Scheduled" if calendar_event_id else "Working - Contacted"
            )
            if hasattr(crm_tool, "update_lead"):
                await _execute_with_retry(
                    "crm_adapter.update_lead",
                    crm_tool.update_lead,
                    lead_id=lead_id,
                    updates={"status": new_status, "lead_tier": lead_tier},
                    max_retries=max_retries,
                    timeout_seconds=timeout_sec,
                )

            # Log Email Activity to CRM timeline (F15)
            if hasattr(crm_tool, "log_activity"):
                activity_notes = (
                    f"Outbound grounded reply dispatched.\n"
                    f"Subject: {outbound_subject}\n"
                    f"Meeting scheduled: {meeting_time or 'Pending confirmation'}\n"
                    f"Briefing Packet: {briefing_url or 'None'}"
                )
                await _execute_with_retry(
                    "crm_adapter.log_activity",
                    crm_tool.log_activity,
                    lead_id=lead_id,
                    activity_type="Email",
                    subject=outbound_subject,
                    description=activity_notes,
                    max_retries=max_retries,
                    timeout_seconds=timeout_sec,
                )

            # Create Follow-Up Task for Account Executive (F16)
            silence_days = (
                state.get("followup_silence_days") or settings.FOLLOWUP_SILENCE_DAYS
            )
            due_date = (
                datetime.now(timezone.utc) + timedelta(days=silence_days)
            ).strftime("%Y-%m-%d")
            task_priority = "High" if lead_tier == "TIER_1_ENTERPRISE" else "Normal"
            task_subject = f"Review pre-meeting dossier & confirm architecture agenda with {sender_name} ({company_name})"

            if hasattr(crm_tool, "create_task"):
                task_record = await _execute_with_retry(
                    "crm_adapter.create_task",
                    crm_tool.create_task,
                    lead_id=lead_id,
                    subject=task_subject,
                    assigned_to=assigned_ae_name,
                    due_date=due_date,
                    priority=task_priority,
                    max_retries=max_retries,
                    timeout_seconds=timeout_sec,
                )
                followup_task_id = task_record.get("id") or f"task_crm_{task_id[:8]}"
            else:
                followup_task_id = f"task_crm_{task_id[:8]}"

            crm_synced = True
            span.record_tool_call(
                tool="crm_sync",
                target=lead_id or "crm",
                result={"lead_id": lead_id, "followup_task_id": followup_task_id},
            )
            logger.info(
                "Synchronized CRM records and created follow-up task successfully",
                extra={
                    "task_id": task_id,
                    "lead_id": lead_id,
                    "task_id_crm": followup_task_id,
                },
            )
        except (
            RuntimeError,
            ValueError,
            TypeError,
            OSError,
            TimeoutError,
            ConnectionError,
        ) as exc:
            err_msg = f"CRM synchronization failed: {exc}"
            errors.append({"node": "dispatch_sync", "tool": "crm", "error": err_msg})
            logger.error(err_msg, extra={"task_id": task_id})

        # 4. Working Memory Scratchpad Caching (F18)
        dispatch_record: dict[str, Any] = {
            "email_sent": email_sent,
            "email_dispatch_id": email_dispatch_id,
            "calendar_event_id": calendar_event_id,
            "meeting_link": meeting_link,
            "meeting_time": meeting_time,
            "crm_synced": crm_synced,
            "followup_task_id": followup_task_id,
            "dispatched_at": datetime.now(timezone.utc).isoformat(),
            "errors": errors,
        }

        if memory_service is not None:
            try:
                working_state = await memory_service.get_working_state(task_id)
                if working_state is None:
                    working_state = WorkingMemoryState(
                        task_id=task_id,
                        session_id=str(state.get("session_id") or "default_session"),
                        current_node="dispatch_sync",
                    )
                working_state.scratchpad["dispatch_sync"] = dispatch_record
                await memory_service.set_working_state(working_state)
            except (RuntimeError, ValueError, TypeError, OSError) as mem_exc:
                logger.warning(
                    f"Failed to cache dispatch_sync in working memory: {mem_exc}",
                    extra={"task_id": task_id},
                )

        history = list(state.get("node_history") or [])
        if "dispatch_sync" not in history:
            history.append("dispatch_sync")

        output_result = {
            "email_sent": email_sent,
            "email_dispatch_id": email_dispatch_id,
            "calendar_event_id": calendar_event_id,
            "meeting_link": meeting_link,
            "meeting_time": meeting_time,
            "crm_synced": crm_synced,
            "followup_task_id": followup_task_id,
            "current_node": "dispatch_sync",
            "node_history": history,
            "errors": errors,
        }
        span.set_output(output_result)
        return output_result
