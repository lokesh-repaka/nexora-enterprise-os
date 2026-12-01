"""HITL approval queue repository."""

from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.approval import HitlApprovalQueue
from backend.app.repositories.base import BaseRepository


class HitlApprovalQueueRepository(BaseRepository[HitlApprovalQueue]):
    """Repository handling Human-in-the-Loop review queue items."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize HitlApprovalQueueRepository."""
        super().__init__(session, HitlApprovalQueue)

    async def get_by_task_id(self, task_id: str) -> HitlApprovalQueue | None:
        """Fetch pending approval queue item by unique task_id."""
        stmt = select(HitlApprovalQueue).where(HitlApprovalQueue.task_id == task_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def search(
        self,
        status: str | None = "PENDING",
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[Sequence[HitlApprovalQueue], int]:
        """Search HITL queue items with optional status filter and total count."""
        stmt = select(HitlApprovalQueue)
        if status and status.strip().upper() != "ALL":
            stmt = stmt.where(
                func.upper(HitlApprovalQueue.status) == status.strip().upper()
            )

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.session.scalar(count_stmt) or 0
        stmt = (
            stmt.order_by(HitlApprovalQueue.created_at.asc()).offset(skip).limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all(), total

    async def list_pending(
        self,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[HitlApprovalQueue]:
        """List pending HITL items requiring human review."""
        stmt = (
            select(HitlApprovalQueue)
            .where(HitlApprovalQueue.status == "PENDING")
            .order_by(HitlApprovalQueue.created_at.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def resolve(
        self,
        task_id: str,
        status: str,
        assigned_operator_id: str | None = None,
        operator_notes: str | None = None,
    ) -> HitlApprovalQueue | None:
        """Resolve a HITL approval item (APPROVED, REJECTED, MODIFIED, EXPIRED)."""
        item = await self.get_by_task_id(task_id)
        if item is None:
            return None

        item.status = status
        item.reviewed_at = datetime.now(timezone.utc)
        if assigned_operator_id is not None:
            item.assigned_operator_id = assigned_operator_id
        if operator_notes is not None:
            item.operator_notes = operator_notes

        await self.session.commit()
        await self.session.refresh(item)
        return item
