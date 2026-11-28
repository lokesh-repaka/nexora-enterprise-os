"""Execution audit log model (strictly append-only)."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from backend.app.models.base import Base, utc_now

if TYPE_CHECKING:
    from backend.app.models.workflow import WorkflowSession

JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class ExecutionAuditLog(Base):
    """Immutable, append-only execution trace logging every node transition and tool call."""

    __tablename__ = "execution_audit_logs"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    task_id: Mapped[str] = mapped_column(
        String(100),
        index=True,
        nullable=False,
    )
    workflow_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workflow_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    node_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    agent_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    tool_called: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    input_payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE,
        nullable=True,
    )
    output_payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE,
        nullable=True,
    )
    execution_time_ms: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    trace_id: Mapped[str | None] = mapped_column(
        String(100),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    # Relationship
    workflow_session: Mapped["WorkflowSession | None"] = relationship(
        back_populates="audit_logs",
    )
