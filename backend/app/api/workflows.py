"""Workflow session browse, polling, and SSE telemetry stream endpoints (P4-3, P10-4)."""

import asyncio
import math
import uuid
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_async_session, get_sessionmaker
from backend.app.core.logging import get_logger
from backend.app.core.observability import (
    WorkflowEvent,
    WorkflowEventType,
    get_event_writer,
)
from backend.app.core.security import TokenPayload, require_viewer
from backend.app.repositories.workflow import WorkflowSessionRepository
from backend.app.schemas.workflow import (
    PaginatedWorkflowsResponse,
    WorkflowSessionDetail,
    WorkflowSessionSummary,
)

logger = get_logger(__name__)

router = APIRouter(tags=["Workflows"])

_SSE_KEEPALIVE_SECONDS: float = 15.0
_SSE_HISTORY_LIMIT: int = 500
_STREAM_CLOSED_STATUSES: frozenset[str] = frozenset(
    {
        "COMPLETED",
        "ARCHIVED_SPAM",
        "REJECTED",
        "FAILED",
        "CANCELLED",
        "PAUSED_HITL",
    }
)
_TERMINAL_EVENT_TYPES: frozenset[WorkflowEventType] = frozenset(
    {
        WorkflowEventType.WORKFLOW_COMPLETE,
        WorkflowEventType.HITL_PAUSED,
        WorkflowEventType.NODE_ERROR,
    }
)


def _format_sse_frame(event: WorkflowEvent) -> str:
    """Format a WorkflowEvent into a W3C SSE frame with id for Last-Event-ID reconnection."""
    return f"id: {event.event_id}\n{event.to_sse()}"


def _filter_events_after_last_id(
    events: list[WorkflowEvent],
    last_event_id: str | None,
) -> list[WorkflowEvent]:
    """Return events occurring strictly after last_event_id if present in history."""
    if not last_event_id:
        return events

    for idx, event in enumerate(events):
        if event.event_id == last_event_id:
            return events[idx + 1 :]
    return events


@router.get("/workflows", response_model=PaginatedWorkflowsResponse)
async def list_workflows(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_viewer)],
    page: Annotated[int, Query(ge=1, description="Page number starting at 1")] = 1,
    size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    status_filter: Annotated[
        str | None, Query(alias="status", description="Filter by lifecycle status")
    ] = None,
) -> PaginatedWorkflowsResponse:
    """Browse workflow execution sessions with pagination and status filters."""
    skip = (page - 1) * size
    repo = WorkflowSessionRepository(session)
    sessions, total = await repo.search(
        status=status_filter,
        skip=skip,
        limit=size,
    )
    pages = max(1, math.ceil(total / size)) if total > 0 else 1

    return PaginatedWorkflowsResponse(
        items=[WorkflowSessionSummary.model_validate(s) for s in sessions],
        total=total,
        page=page,
        size=size,
        pages=pages,
    )


@router.get("/workflows/{workflow_id}", response_model=WorkflowSessionDetail)
async def get_workflow(
    workflow_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_viewer)],
) -> WorkflowSessionDetail:
    """Retrieve detailed workflow state, deterministic ICP lead score, and citations (F1, F19)."""
    repo = WorkflowSessionRepository(session)
    wf_session = await repo.get_with_relations(workflow_id)
    if not wf_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow session with ID '{workflow_id}' not found",
        )
    return WorkflowSessionDetail.model_validate(wf_session)


@router.get("/workflows/{workflow_id}/events")
async def stream_workflow_events(
    workflow_id: uuid.UUID,
    request: Request,
    _: Annotated[TokenPayload, Depends(require_viewer)],
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
    follow: Annotated[
        bool,
        Query(
            description="When true, keeps SSE stream open for active workflows until terminal/HITL event."
        ),
    ] = True,
) -> StreamingResponse:
    """Stream real-time and historical workflow telemetry via Server-Sent Events (F1, F19)."""
    # Use a short-lived DB session so we never hold a pooled connection open for the SSE lifetime
    async with get_sessionmaker()() as db_session:
        repo = WorkflowSessionRepository(db_session)
        wf_session = await repo.get(workflow_id)

    if not wf_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow session with ID '{workflow_id}' not found",
        )

    task_id = wf_session.task_id
    initial_status = (wf_session.status or "").upper()
    event_writer = get_event_writer()

    async def event_generator() -> AsyncGenerator[str, None]:
        seen_ids: set[str] = set()
        should_follow = follow and initial_status not in _STREAM_CLOSED_STATUSES

        if not should_follow:
            history = await event_writer.get_events(task_id, limit=_SSE_HISTORY_LIMIT)
            for event in _filter_events_after_last_id(history, last_event_id):
                if event.event_id not in seen_ids:
                    seen_ids.add(event.event_id)
                    yield _format_sse_frame(event)
            return

        # Subscribe BEFORE reading history so zero live events are missed across the boundary
        try:
            async with event_writer.subscription_queue(task_id) as queue:
                history = await event_writer.get_events(
                    task_id, limit=_SSE_HISTORY_LIMIT
                )
                replay_events = _filter_events_after_last_id(history, last_event_id)
                for hist_event in history:
                    seen_ids.add(hist_event.event_id)

                for event in replay_events:
                    yield _format_sse_frame(event)
                    if event.event_type in _TERMINAL_EVENT_TYPES:
                        return

                while True:
                    if await request.is_disconnected():
                        logger.debug(
                            "SSE client disconnected",
                            extra={"task_id": task_id, "workflow_id": str(workflow_id)},
                        )
                        return

                    try:
                        live_event = await asyncio.wait_for(
                            queue.get(),
                            timeout=_SSE_KEEPALIVE_SECONDS,
                        )
                    except TimeoutError:
                        if await request.is_disconnected():
                            return
                        yield ": keepalive\n\n"
                        continue

                    if live_event.event_id in seen_ids:
                        continue
                    seen_ids.add(live_event.event_id)
                    yield _format_sse_frame(live_event)

                    if live_event.event_type in _TERMINAL_EVENT_TYPES:
                        return
        except asyncio.CancelledError:
            logger.debug(
                "SSE stream cancelled by client",
                extra={"task_id": task_id, "workflow_id": str(workflow_id)},
            )
            return

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
