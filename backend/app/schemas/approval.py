"""Pydantic v2 schemas for Human-in-the-Loop (HITL) Approval Queue API (Phase 11 Task P11-1).

Proves F11, F12, F20:
- Strict Decimal monetary precision for deal_value_estimate (zero float drift).
- Validated request payloads for approve, reject, and modify human decisions.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class HitlApprovalItem(BaseModel):
    """Detailed HITL approval queue item schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: str
    workflow_session_id: uuid.UUID | None = None
    inquiry_id: uuid.UUID | None = None
    deal_value_estimate: Decimal
    trigger_reasons: list[str] = Field(default_factory=list)
    proposed_draft_subject: str
    proposed_draft_body: str
    cited_sources: list[dict[str, Any]] = Field(default_factory=list)
    status: str
    assigned_operator_id: str | None = None
    operator_notes: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @field_serializer("deal_value_estimate")
    def serialize_deal_value(self, value: Decimal) -> str:
        """Serialize Decimal monetary estimate with exact 2 decimal places."""
        return f"{value:.2f}"


class PaginatedApprovalsResponse(BaseModel):
    """Paginated envelope for HITL approval queue listings."""

    items: list[HitlApprovalItem]
    total: int
    page: int
    size: int
    pages: int


class ApprovalApproveRequest(BaseModel):
    """Request body for POST /api/v1/approvals/{id}/approve."""

    notes: str | None = Field(default=None, max_length=2000)


class ApprovalRejectRequest(BaseModel):
    """Request body for POST /api/v1/approvals/{id}/reject."""

    reason: str = Field(..., min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def validate_reason_not_blank(cls, v: str) -> str:
        """Ensure rejection rationale contains non-whitespace characters."""
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Rejection reason must not be blank")
        return cleaned


class ApprovalModifyRequest(BaseModel):
    """Request body for POST /api/v1/approvals/{id}/modify."""

    revised_draft_text: str = Field(..., min_length=1, max_length=20000)
    revised_draft_subject: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("revised_draft_text")
    @classmethod
    def validate_draft_not_blank(cls, v: str) -> str:
        """Ensure human-edited draft text is non-empty."""
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Revised draft text must not be blank")
        return cleaned


class ApprovalDecisionResponse(BaseModel):
    """Response schema for approve, reject, and modify HITL decisions."""

    id: uuid.UUID
    status: str
    task_id: str
    actor: str
    resumed: bool
    notes: str | None = None
