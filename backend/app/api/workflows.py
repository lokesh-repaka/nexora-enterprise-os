"""Workflow session browse and status polling endpoints (Phase 4 Task P4-3)."""

import math
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_async_session
from backend.app.core.security import TokenPayload, require_viewer
from backend.app.repositories.workflow import WorkflowSessionRepository
from backend.app.schemas.workflow import (
    PaginatedWorkflowsResponse,
    WorkflowSessionDetail,
    WorkflowSessionSummary,
)

router = APIRouter(tags=["Workflows"])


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
    """Retrieve detailed workflow state, deterministic ICP lead score, and citations (F19)."""
    repo = WorkflowSessionRepository(session)
    wf_session = await repo.get_with_relations(workflow_id)
    if not wf_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow session with ID '{workflow_id}' not found",
        )
    return WorkflowSessionDetail.model_validate(wf_session)
