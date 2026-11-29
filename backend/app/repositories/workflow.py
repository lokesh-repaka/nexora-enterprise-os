"""WorkflowSession and InboundInquiry repositories."""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.models.workflow import InboundInquiry, WorkflowSession
from backend.app.repositories.base import BaseRepository


class WorkflowSessionRepository(BaseRepository[WorkflowSession]):
    """Repository handling WorkflowSession lifecycle persistence."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize WorkflowSessionRepository."""
        super().__init__(session, WorkflowSession)

    async def get_by_task_id(self, task_id: str) -> WorkflowSession | None:
        """Fetch workflow session by unique task_id."""
        stmt = select(WorkflowSession).where(WorkflowSession.task_id == task_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_relations(
        self, workflow_id: uuid.UUID
    ) -> WorkflowSession | None:
        """Fetch workflow session with eager-loaded inquiries and HITL approval items."""
        stmt = (
            select(WorkflowSession)
            .where(WorkflowSession.id == workflow_id)
            .options(
                selectinload(WorkflowSession.inquiries),
                selectinload(WorkflowSession.hitl_queue_items),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def search(
        self,
        status: str | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[Sequence[WorkflowSession], int]:
        """Search and filter workflow sessions with total count."""
        stmt = select(WorkflowSession)
        if status:
            stmt = stmt.where(
                func.upper(WorkflowSession.status) == status.strip().upper()
            )

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.session.scalar(count_stmt) or 0
        stmt = (
            stmt.order_by(WorkflowSession.created_at.desc()).offset(skip).limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all(), total

    async def update_status(
        self,
        task_id: str,
        status: str,
        current_node: str | None = None,
        checkpoint_id: str | None = None,
        state_snapshot: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> WorkflowSession | None:
        """Update workflow status and checkpoint state atomically."""
        session_obj = await self.get_by_task_id(task_id)
        if session_obj is None:
            return None

        session_obj.status = status
        if current_node is not None:
            session_obj.current_node = current_node
        if checkpoint_id is not None:
            session_obj.checkpoint_id = checkpoint_id
        if state_snapshot is not None:
            session_obj.state_snapshot = state_snapshot
        if error_message is not None:
            session_obj.error_message = error_message

        await self.session.commit()
        await self.session.refresh(session_obj)
        return session_obj

    async def list_by_status(
        self,
        status: str,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[WorkflowSession]:
        """List workflow sessions filtered by lifecycle status."""
        return await self.list(skip=skip, limit=limit, status=status)


class InboundInquiryRepository(BaseRepository[InboundInquiry]):
    """Repository handling InboundInquiry triage records."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize InboundInquiryRepository."""
        super().__init__(session, InboundInquiry)

    async def get_by_task_id(self, task_id: str) -> InboundInquiry | None:
        """Fetch inquiry record by unique task_id."""
        stmt = select(InboundInquiry).where(InboundInquiry.task_id == task_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_account(
        self,
        account_id: uuid.UUID,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[InboundInquiry]:
        """List all inquiries associated with an enterprise account."""
        return await self.list(skip=skip, limit=limit, account_id=account_id)

    async def list_by_status(
        self,
        status: str,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[InboundInquiry]:
        """List inquiries by processing status."""
        return await self.list(skip=skip, limit=limit, status=status)
