"""Human-in-the-Loop (HITL) Approval Queue API endpoints (Phase 11 Task P11-1).

Proves F11, F12, F20:
- Strictly RBAC-gated to operator and admin roles (viewer and sdr receive 403 Forbidden).
- Enforces anti-replay one-time transitions (409 Conflict on already-resolved items).
- Preserves strict layering: api -> services -> repositories -> models.
"""

import math
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_async_session
from backend.app.core.logging import get_trace_id
from backend.app.core.security import TokenPayload, require_operator
from backend.app.schemas.approval import (
    ApprovalApproveRequest,
    ApprovalDecisionResponse,
    ApprovalModifyRequest,
    ApprovalRejectRequest,
    HitlApprovalItem,
    PaginatedApprovalsResponse,
)
from backend.app.services.approval_service import (
    ApprovalConflictError,
    ApprovalNotFoundError,
    ApprovalService,
)

router = APIRouter(tags=["HITL Approvals"])


@router.get("/approvals", response_model=PaginatedApprovalsResponse)
async def list_approvals(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_operator)],
    page: Annotated[int, Query(ge=1, description="Page number starting at 1")] = 1,
    size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    status_filter: Annotated[
        str | None,
        Query(
            alias="status",
            description="Filter by queue status (PENDING, APPROVED, REJECTED, MODIFIED, or ALL)",
        ),
    ] = "PENDING",
) -> PaginatedApprovalsResponse:
    """List HITL approval queue items requiring human operator sign-off (F11, F20)."""
    service = ApprovalService(session)
    items, total = await service.list_queue(
        status_filter=status_filter,
        page=page,
        size=size,
    )
    pages = max(1, math.ceil(total / size)) if total > 0 else 1
    return PaginatedApprovalsResponse(
        items=[HitlApprovalItem.model_validate(item) for item in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
    )


@router.get("/approvals/{approval_id}", response_model=HitlApprovalItem)
async def get_approval(
    approval_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_operator)],
) -> HitlApprovalItem:
    """Retrieve detailed review dossier for a single HITL approval item (F11, F20)."""
    service = ApprovalService(session)
    try:
        item = await service.get_item(approval_id)
    except ApprovalNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    return HitlApprovalItem.model_validate(item)


@router.post(
    "/approvals/{approval_id}/approve", response_model=ApprovalDecisionResponse
)
async def approve_item(
    approval_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    current_user: Annotated[TokenPayload, Depends(require_operator)],
    payload: ApprovalApproveRequest | None = None,
) -> ApprovalDecisionResponse:
    """Approve a pending HITL draft proposal and trigger workflow resumption (F11, F12, F20)."""
    service = ApprovalService(session)
    notes = payload.notes if payload is not None else None
    try:
        item = await service.approve(
            approval_id=approval_id,
            actor=current_user.email,
            notes=notes,
            trace_id=get_trace_id(),
        )
    except ApprovalNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except ApprovalConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None

    return ApprovalDecisionResponse(
        id=item.id,
        status=item.status,
        task_id=item.task_id,
        actor=current_user.email,
        resumed=True,
        notes=item.operator_notes,
    )


@router.post("/approvals/{approval_id}/reject", response_model=ApprovalDecisionResponse)
async def reject_item(
    approval_id: uuid.UUID,
    payload: ApprovalRejectRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    current_user: Annotated[TokenPayload, Depends(require_operator)],
) -> ApprovalDecisionResponse:
    """Reject a pending HITL draft proposal and halt outbound dispatch (F11, F20)."""
    service = ApprovalService(session)
    try:
        item = await service.reject(
            approval_id=approval_id,
            actor=current_user.email,
            reason=payload.reason,
            trace_id=get_trace_id(),
        )
    except ApprovalNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except ApprovalConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None

    return ApprovalDecisionResponse(
        id=item.id,
        status=item.status,
        task_id=item.task_id,
        actor=current_user.email,
        resumed=False,
        notes=item.operator_notes,
    )


@router.post("/approvals/{approval_id}/modify", response_model=ApprovalDecisionResponse)
async def modify_item(
    approval_id: uuid.UUID,
    payload: ApprovalModifyRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    current_user: Annotated[TokenPayload, Depends(require_operator)],
) -> ApprovalDecisionResponse:
    """Override a pending HITL proposal draft with human edits and resume dispatch (F12, F20)."""
    service = ApprovalService(session)
    try:
        item = await service.modify(
            approval_id=approval_id,
            actor=current_user.email,
            revised_draft_text=payload.revised_draft_text,
            revised_draft_subject=payload.revised_draft_subject,
            notes=payload.notes,
            trace_id=get_trace_id(),
        )
    except ApprovalNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except ApprovalConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None

    return ApprovalDecisionResponse(
        id=item.id,
        status=item.status,
        task_id=item.task_id,
        actor=current_user.email,
        resumed=True,
        notes=item.operator_notes,
    )
