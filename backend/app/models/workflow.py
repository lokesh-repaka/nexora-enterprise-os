"""WorkflowSession and InboundInquiry domain models."""

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from backend.app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from backend.app.models.account import Account
    from backend.app.models.approval import HitlApprovalQueue
    from backend.app.models.audit import ExecutionAuditLog

JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class WorkflowSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Lifecycle session for an end-to-end autonomous business operations workflow."""

    __tablename__ = "workflow_sessions"

    task_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="running",
        index=True,
        nullable=False,
    )
    current_node: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    checkpoint_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    state_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSON_TYPE,
        default=dict,
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Relationships
    inquiries: Mapped[list["InboundInquiry"]] = relationship(
        back_populates="workflow_session",
    )
    audit_logs: Mapped[list["ExecutionAuditLog"]] = relationship(
        back_populates="workflow_session",
        order_by="ExecutionAuditLog.created_at",
    )
    hitl_queue_items: Mapped[list["HitlApprovalQueue"]] = relationship(
        back_populates="workflow_session",
    )


class InboundInquiry(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Inbound customer or prospect communication (email event)."""

    __tablename__ = "inbound_inquiries"

    task_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        index=True,
        nullable=False,
    )
    workflow_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workflow_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sender_email: Mapped[str] = mapped_column(
        String(255),
        index=True,
        nullable=False,
    )
    sender_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    subject: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    body_plain: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    intent: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    sentiment: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    urgency: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    icp_score: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="PROCESSING",
        index=True,
        nullable=False,
    )

    # Relationships
    account: Mapped["Account | None"] = relationship(
        back_populates="inquiries",
    )
    workflow_session: Mapped[WorkflowSession | None] = relationship(
        back_populates="inquiries",
    )
    hitl_queue_items: Mapped[list["HitlApprovalQueue"]] = relationship(
        back_populates="inquiry",
    )
