"""Pydantic v2 schemas for Workflow session browse, polling, and telemetry endpoints (P4-3, P10-4)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _normalize_citations(
    raw_citations: Any,
    raw_used_citations: Any = None,
) -> list[str]:
    """Normalize heterogeneous citation records (str or KnowledgeCitation dicts) into canonical strings."""
    normalized: list[str] = []
    seen: set[str] = set()

    def _add(token: str) -> None:
        cleaned = token.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)

    if isinstance(raw_citations, list):
        for item in raw_citations:
            if isinstance(item, str):
                _add(item)
            elif isinstance(item, dict):
                citation_str = item.get("citation_str")
                if isinstance(citation_str, str) and citation_str.strip():
                    _add(citation_str)
                else:
                    doc_id = item.get("doc_id")
                    section = item.get("section")
                    if doc_id and section:
                        _add(f"[{doc_id}:{section}]")
                    elif doc_id:
                        _add(f"[{doc_id}]")

    if not normalized and isinstance(raw_used_citations, list):
        for item in raw_used_citations:
            if isinstance(item, str):
                _add(item)

    return normalized


def _normalize_hitl_reasons(
    raw_reason: Any,
    raw_reasons: Any,
) -> tuple[str | None, list[str]]:
    """Normalize singular hitl_reason and plural hitl_reasons into consistent contract fields."""
    reasons_list: list[str] = []
    if isinstance(raw_reasons, list):
        reasons_list = [str(r).strip() for r in raw_reasons if str(r).strip()]
    elif isinstance(raw_reasons, str) and raw_reasons.strip():
        reasons_list = [raw_reasons.strip()]

    if isinstance(raw_reason, str) and raw_reason.strip():
        cleaned_reason = raw_reason.strip()
        reason_str: str | None = cleaned_reason
        if not reasons_list:
            reasons_list = [cleaned_reason]
    elif isinstance(raw_reason, list):
        parsed = [str(r).strip() for r in raw_reason if str(r).strip()]
        if not reasons_list:
            reasons_list = parsed
        reason_str = "; ".join(reasons_list) if reasons_list else None
    else:
        reason_str = "; ".join(reasons_list) if reasons_list else None

    return reason_str, reasons_list


def _normalize_lead_score(snapshot: dict[str, Any], inquiries: list[Any]) -> int | None:
    """Safely extract integer ICP score from snapshot (lead_score/icp_score) or linked inquiry."""
    raw_score = snapshot.get("lead_score")
    if raw_score is None:
        raw_score = snapshot.get("icp_score")
    if raw_score is None and inquiries:
        raw_score = getattr(inquiries[0], "icp_score", None)
    if raw_score is None:
        return None
    try:
        return round(float(raw_score))
    except (TypeError, ValueError):
        return None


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
    """Detailed workflow session schema with synthesized ICP scoring and citations (F1, F19)."""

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
    hitl_reasons: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    node_history: list[str] = Field(default_factory=list)
    intent: str | None = None
    sentiment: str | None = None
    urgency: str | None = None
    assigned_ae_name: str | None = None
    draft_subject: str | None = None
    draft_response: str | None = None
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
            inquiry = inquiries[0] if inquiries else None
            inquiry_id = inquiry.id if inquiry else snapshot.get("inquiry_id")

            # Extract ICP / HITL fields from snapshot or inquiry
            lead_score = _normalize_lead_score(snapshot, inquiries)
            lead_tier = snapshot.get("lead_tier") or snapshot.get("tier")
            estimated_acv = (
                snapshot.get("estimated_acv")
                if snapshot.get("estimated_acv") is not None
                else snapshot.get("deal_value")
            )
            requires_hitl = bool(
                snapshot.get("requires_hitl")
                or snapshot.get("hitl_required")
                or getattr(data, "hitl_queue_items", None)
            )
            hitl_reason, hitl_reasons = _normalize_hitl_reasons(
                snapshot.get("hitl_reason"),
                snapshot.get("hitl_reasons"),
            )
            citations = _normalize_citations(
                snapshot.get("citations"),
                snapshot.get("used_citations"),
            )
            raw_history = snapshot.get("node_history")
            node_history = (
                [str(n) for n in raw_history] if isinstance(raw_history, list) else []
            )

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
                "hitl_reasons": hitl_reasons,
                "citations": citations,
                "node_history": node_history,
                "intent": snapshot.get("intent")
                or (inquiry.intent if inquiry else None),
                "sentiment": snapshot.get("sentiment")
                or (inquiry.sentiment if inquiry else None),
                "urgency": snapshot.get("urgency")
                or (inquiry.urgency if inquiry else None),
                "assigned_ae_name": snapshot.get("assigned_ae_name"),
                "draft_subject": snapshot.get("draft_subject"),
                "draft_response": snapshot.get("draft_response"),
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
