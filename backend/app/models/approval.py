"""Human-in-the-Loop (HITL) approval queue domain model."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from backend.app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from backend.app.models.workflow import InboundInquiry, WorkflowSession

JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class HitlApprovalQueue(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Pending governance gate approval item requiring human operator sign-off."""

    __tablename__ = "hitl_approval_queue"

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
    inquiry_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("inbound_inquiries.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    deal_value_estimate: Mapped[Decimal] = mapped_column(
        Numeric(12, 2, asdecimal=True),
        default=Decimal("0.00"),
        nullable=False,
    )
    trigger_reasons: Mapped[list[str]] = mapped_column(
        JSON_TYPE,
        default=list,
        nullable=False,
    )
    proposed_draft_subject: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    proposed_draft_body: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    cited_sources: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON_TYPE,
        default=list,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(50),
        default="PENDING",
        index=True,
        nullable=False,
    )
    assigned_operator_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    operator_notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    workflow_session: Mapped["WorkflowSession | None"] = relationship(
        back_populates="hitl_queue_items",
    )
    inquiry: Mapped["InboundInquiry | None"] = relationship(
        back_populates="hitl_queue_items",
    )
