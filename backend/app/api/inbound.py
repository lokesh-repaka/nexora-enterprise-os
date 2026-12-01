"""Inbound email webhook endpoint and asynchronous workflow runner (Phase 10 Task P10-3).

Proves F1: Ingest raw inbound customer emails, wrap content in <untrusted_inbound_data>
delimiters (N8), persist initial WorkflowSession and InboundInquiry records, trigger
compiled LangGraph workflow in BackgroundTask, and return 202 Accepted response.
"""

import uuid
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Response, status
from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncSession

from agents.graph import build_graph
from agents.state import create_initial_agent_state
from backend.app.core.db import get_async_session, get_sessionmaker
from backend.app.core.guardrails import scan_and_wrap_untrusted_content
from backend.app.core.logging import (
    get_logger,
    get_request_id,
    get_trace_id,
)
from backend.app.core.observability import (
    WorkflowEvent,
    WorkflowEventType,
    get_current_trace_id,
    get_event_writer,
    trace_context,
)
from backend.app.models.workflow import InboundInquiry, WorkflowSession
from backend.app.repositories.workflow import (
    InboundInquiryRepository,
    WorkflowSessionRepository,
)
from backend.app.schemas.inbound import InboundEmailRequest, InboundEmailResponse
from backend.app.services.approval_service import ApprovalService

logger = get_logger(__name__)

router = APIRouter(tags=["Inbound"])


def _serialize_state_for_db(obj: Any) -> Any:
    """Recursively convert Decimals, UUIDs, and Pydantic models for JSON database storage."""
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if hasattr(obj, "model_dump"):
        return _serialize_state_for_db(obj.model_dump(mode="json"))
    if isinstance(obj, dict):
        return {str(k): _serialize_state_for_db(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialize_state_for_db(item) for item in obj]
    return obj


async def run_workflow_background(
    task_id: str,
    session_id: uuid.UUID,
    sender: str,
    recipient: str,
    subject: str,
    body: str,
    trace_id: str,
    sanitized_body: str | None = None,
    injection_risk: bool = False,
) -> None:
    """Background task executing the LangGraph workflow graph and persisting final state."""
    with trace_context(trace_id):
        logger.info(
            "Starting background LangGraph workflow execution",
            extra={"task_id": task_id, "session_id": str(session_id)},
        )

        session_factory = get_sessionmaker()

        # Update initial running status in DB
        try:
            async with session_factory() as session:
                session_repo = WorkflowSessionRepository(session)
                await session_repo.update_status(
                    task_id=task_id,
                    status="RUNNING",
                    current_node="intake_classify",
                )
        except Exception as db_exc:  # noqa: BLE001
            logger.warning(
                f"Failed to update session status to RUNNING: {db_exc}",
                extra={"task_id": task_id},
            )

        # Build initial agent state
        initial_state = create_initial_agent_state(
            task_id=task_id,
            session_id=str(session_id),
            sender=sender,
            recipient=recipient,
            subject=subject,
            body=body,
            sanitized_body=sanitized_body,
            workflow_session_id=str(session_id),
        )
        if injection_risk:
            initial_state["injection_risk"] = True

        # Build and invoke compiled StateGraph
        graph = build_graph()
        config: RunnableConfig = {"configurable": {"thread_id": task_id}}

        try:
            final_state = await graph.ainvoke(initial_state, config=config)

            # Determine workflow lifecycle status
            is_spam = bool(final_state.get("is_spam", False))
            requires_hitl = bool(final_state.get("requires_hitl", False))
            hitl_status = str(final_state.get("hitl_status") or "").upper()

            raw_workflow_status = final_state.get("workflow_status")
            if is_spam or raw_workflow_status == "ARCHIVED_SPAM":
                final_status = "ARCHIVED_SPAM"
            elif requires_hitl and hitl_status != "APPROVED":
                final_status = "PAUSED_HITL"
            elif raw_workflow_status:
                final_status = str(raw_workflow_status).upper()
            else:
                final_status = "COMPLETED"

            current_node = str(final_state.get("current_node") or "audit_close")
            serialized_snapshot = _serialize_state_for_db(final_state)

            async with session_factory() as session:
                session_repo = WorkflowSessionRepository(session)
                inquiry_repo = InboundInquiryRepository(session)

                inquiry = await inquiry_repo.get_by_task_id(task_id)

                # When paused at interrupt_before=["hitl_wait"], persist queue item & push SSE event (F11)
                if final_status == "PAUSED_HITL":
                    approval_service = ApprovalService(session)
                    queue_item = await approval_service.enqueue_from_agent_state(
                        final_state,
                        workflow_session_id=session_id,
                        inquiry_id=inquiry.id if inquiry else None,
                    )
                    serialized_snapshot["hitl_queue_id"] = str(queue_item.id)
                    await get_event_writer().write_event(
                        WorkflowEvent(
                            event_type=WorkflowEventType.HITL_PAUSED,
                            task_id=task_id,
                            workflow_session_id=str(session_id),
                            trace_id=trace_id,
                            node="hitl_wait",
                            agent="Supervisor",
                            payload={
                                "hitl_queue_id": str(queue_item.id),
                                "deal_size": f"{queue_item.deal_value_estimate:.2f}",
                                "hitl_reasons": list(queue_item.trigger_reasons),
                            },
                        )
                    )

                await session_repo.update_status(
                    task_id=task_id,
                    status=final_status,
                    current_node=current_node,
                    state_snapshot=serialized_snapshot,
                )

                if inquiry:
                    inquiry.status = final_status
                    inquiry.intent = final_state.get("intent")
                    inquiry.sentiment = final_state.get("sentiment")
                    inquiry.urgency = final_state.get("urgency")
                    icp = final_state.get("icp_score")
                    if icp is not None:
                        inquiry.icp_score = int(icp)
                    await session.commit()

            logger.info(
                "Background LangGraph workflow completed",
                extra={"task_id": task_id, "final_status": final_status},
            )

        except Exception as exc:
            logger.exception(
                "Background LangGraph workflow failed",
                extra={"task_id": task_id},
            )
            try:
                async with session_factory() as session:
                    session_repo = WorkflowSessionRepository(session)
                    await session_repo.update_status(
                        task_id=task_id,
                        status="FAILED",
                        error_message=str(exc),
                    )
            except Exception as update_exc:  # noqa: BLE001
                logger.error(
                    f"Failed to record FAILED status on workflow session: {update_exc}",
                    extra={"task_id": task_id},
                )


@router.post(
    "/inbound/email",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=InboundEmailResponse,
)
async def ingest_inbound_email(
    payload: InboundEmailRequest,
    background_tasks: BackgroundTasks,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> InboundEmailResponse:
    """Ingest raw inbound email, initialize tracking records, and schedule workflow (F1)."""
    # 1. Resolve trace and request context
    active_trace = get_trace_id() or get_current_trace_id()
    active_request = get_request_id()

    # 2. Generate unique session and task identifiers
    session_id = uuid.uuid4()
    task_id = f"task-{session_id.hex[:12]}"

    # 3. Guardrails: sanitize and wrap inbound text in <untrusted_inbound_data> container (N8)
    sanitized_body, scan_result = scan_and_wrap_untrusted_content(
        content=payload.body_text,
        source_type="inbound_email",
        metadata={
            "sender": payload.sender,
            "subject": payload.subject,
            "message_id": payload.message_id,
        },
    )

    if scan_result.injection_risk:
        logger.warning(
            "Prompt injection indicator detected in inbound email body",
            extra={
                "task_id": task_id,
                "sender": payload.sender,
                "risk_patterns": scan_result.detected_patterns,
            },
        )

    # 4. Create and persist WorkflowSession and InboundInquiry
    wf_session = WorkflowSession(
        id=session_id,
        task_id=task_id,
        status="ACCEPTED",
        current_node="intake_classify",
        state_snapshot={
            "task_id": task_id,
            "workflow_session_id": str(session_id),
            "sender": payload.sender,
            "recipient": payload.recipient,
            "subject": payload.subject,
            "injection_risk": scan_result.injection_risk,
        },
    )
    session.add(wf_session)

    inquiry = InboundInquiry(
        id=uuid.uuid4(),
        task_id=task_id,
        workflow_session_id=session_id,
        sender_email=payload.sender,
        subject=payload.subject,
        body_plain=payload.body_text,
        status="PROCESSING",
    )
    session.add(inquiry)

    await session.commit()

    # 5. Schedule LangGraph workflow as asynchronous BackgroundTask
    background_tasks.add_task(
        run_workflow_background,
        task_id=task_id,
        session_id=session_id,
        sender=payload.sender,
        recipient=payload.recipient,
        subject=payload.subject,
        body=payload.body_text,
        trace_id=active_trace,
        sanitized_body=sanitized_body,
        injection_risk=scan_result.injection_risk,
    )

    # 6. Set trace and request headers on response
    response.headers["X-Trace-Id"] = active_trace
    if active_request:
        response.headers["X-Request-ID"] = active_request

    return InboundEmailResponse(
        session_id=session_id,
        status="ACCEPTED",
        telemetry_stream_url=f"/api/v1/workflows/{session_id}/events",
        status_poll_url=f"/api/v1/workflows/{session_id}",
        trace_id=active_trace,
    )
