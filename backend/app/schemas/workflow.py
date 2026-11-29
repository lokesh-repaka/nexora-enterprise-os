"""Pydantic v2 schemas for Workflow session browse endpoints (Phase 4 Task P4-3)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class WorkflowSessionSummary(BaseModel):
    """Summary schema for paginated workflow session listings."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: str
    status: str
    state: str = ""
    current_node: str | None = None
    checkpoint_id: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def populate_state(cls, data: Any) -> Any:
        """Ensure state field mirrors status if not explicitly set."""
        if isinstance(data, dict):
            if "state" not in data or not data["state"]:
                data["state"] = data.get("status", "")
        elif hasattr(data, "status") and not getattr(data, "state", None):
            # SQLAlchemy model or object
            data.state = getattr(data, "status", "")
        return data


class WorkflowSessionDetail(BaseModel):
    """Detailed workflow session schema with synthesized ICP scoring and citations."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: str
    status: str
    state: str = ""
    inquiry_id: uuid.UUID | None = None
    lead_score: int | None = None
    lead_tier: str | None = None
    estimated_acv: Decimal | str | None = None
    requires_hitl: bool = False
    hitl_reason: str | None = None
    citations: list[str] = Field(default_factory=list)
    current_node: str | None = None
    checkpoint_id: str | None = None
    state_snapshot: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def populate_detail_fields(cls, data: Any) -> Any:
        """Extract and synthesize contract fields from state snapshot and relations."""
        if hasattr(data, "__dict__"):
            # SQLAlchemy model object
            status_val = getattr(data, "status", "")
            snapshot = getattr(data, "state_snapshot", None) or {}
            inquiries = getattr(data, "inquiries", None) or []
            inquiry_id = inquiries[0].id if inquiries else snapshot.get("inquiry_id")

            # Extract ICP / HITL fields from snapshot or inquiry
            lead_score = snapshot.get("lead_score") or snapshot.get("icp_score")
            if lead_score is None and inquiries:
                lead_score = inquiries[0].icp_score

            lead_tier = snapshot.get("lead_tier") or snapshot.get("tier")
            estimated_acv = snapshot.get("estimated_acv") or snapshot.get("deal_value")
            requires_hitl = bool(
                snapshot.get("requires_hitl")
                or snapshot.get("hitl_required")
                or getattr(data, "hitl_queue_items", None)
            )
            hitl_reason = snapshot.get("hitl_reason") or snapshot.get("hitl_reasons")
            citations = snapshot.get("citations") or []

            return {
                "id": data.id,
                "task_id": data.task_id,
                "status": status_val,
                "state": status_val,
                "inquiry_id": inquiry_id,
                "lead_score": lead_score,
                "lead_tier": lead_tier,
                "estimated_acv": estimated_acv,
                "requires_hitl": requires_hitl,
                "hitl_reason": hitl_reason,
                "citations": citations,
                "current_node": getattr(data, "current_node", None),
                "checkpoint_id": getattr(data, "checkpoint_id", None),
                "state_snapshot": snapshot,
                "error_message": getattr(data, "error_message", None),
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }
        elif isinstance(data, dict):
            if "state" not in data or not data["state"]:
                data["state"] = data.get("status", "")
        return data


class PaginatedWorkflowsResponse(BaseModel):
    """Paginated envelope for workflow session summaries."""

    items: list[WorkflowSessionSummary]
    total: int
    page: int
    size: int
    pages: int
