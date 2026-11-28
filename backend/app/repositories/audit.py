"""ExecutionAuditLog repository (strictly append-only)."""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.audit import ExecutionAuditLog


class ExecutionAuditLogRepository:
    """Repository managing immutable, append-only execution trace logging.

    Invariant: Zero update or delete methods permitted.
    """

    def __init__(self, session: AsyncSession) -> None:
        """Initialize ExecutionAuditLogRepository."""
        self.session = session

    async def append(
        self,
        task_id: str,
        node_name: str,
        agent_name: str,
        tool_called: str | None = None,
        input_payload: dict[str, Any] | None = None,
        output_payload: dict[str, Any] | None = None,
        execution_time_ms: int | None = None,
        trace_id: str | None = None,
        workflow_session_id: uuid.UUID | None = None,
    ) -> ExecutionAuditLog:
        """Append an immutable audit entry and commit the transaction."""
        entry = ExecutionAuditLog(
            task_id=task_id,
            node_name=node_name,
            agent_name=agent_name,
            tool_called=tool_called,
            input_payload=input_payload,
            output_payload=output_payload,
            execution_time_ms=execution_time_ms,
            trace_id=trace_id,
            workflow_session_id=workflow_session_id,
        )
        self.session.add(entry)
        await self.session.commit()
        await self.session.refresh(entry)
        return entry

    async def get_by_id(self, id_: int) -> ExecutionAuditLog | None:
        """Fetch audit log record by primary key."""
        return await self.session.get(ExecutionAuditLog, id_)

    async def list_by_task_id(
        self,
        task_id: str,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[ExecutionAuditLog]:
        """List audit events for a task in chronological order."""
        stmt = (
            select(ExecutionAuditLog)
            .where(ExecutionAuditLog.task_id == task_id)
            .order_by(ExecutionAuditLog.created_at.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_trace_id(
        self,
        trace_id: str,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[ExecutionAuditLog]:
        """List audit events affiliated with a distributed trace_id."""
        stmt = (
            select(ExecutionAuditLog)
            .where(ExecutionAuditLog.trace_id == trace_id)
            .order_by(ExecutionAuditLog.created_at.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count(self, task_id: str | None = None) -> int:
        """Count total audit logs, optionally filtered by task_id."""
        stmt = select(func.count()).select_from(ExecutionAuditLog)
        if task_id is not None:
            stmt = stmt.where(ExecutionAuditLog.task_id == task_id)
        result = await self.session.execute(stmt)
        return result.scalar_one()
