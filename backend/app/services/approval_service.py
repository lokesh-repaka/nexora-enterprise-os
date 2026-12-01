"""Human-in-the-Loop (HITL) Approval Service (Phase 11 Task P11-1).

Enforces:
- Strict layering: api -> services -> repositories -> models.
- Anti-replay invariant: One-time PENDING -> APPROVED / REJECTED / MODIFIED transitions.
- Linked WorkflowSession state synchronization for downstream LangGraph resumption.
- Strictly append-only ExecutionAuditLog recording for every human decision (N5).
"""

import uuid
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.models.approval import HitlApprovalQueue
from backend.app.repositories.approval import HitlApprovalQueueRepository
from backend.app.repositories.audit import ExecutionAuditLogRepository
from backend.app.repositories.workflow import WorkflowSessionRepository

logger = get_logger(__name__)


class ApprovalNotFoundError(Exception):
    """Raised when an approval queue item UUID does not exist."""


class ApprovalConflictError(Exception):
    """Raised when attempting to resolve an already-resolved HITL approval item (anti-replay)."""


class ApprovalService:
    """Business logic coordinating HITL review queue operations and audit trails."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize ApprovalService with repository dependencies."""
        self.session = session
        self.approval_repo = HitlApprovalQueueRepository(session)
        self.workflow_repo = WorkflowSessionRepository(session)
        self.audit_repo = ExecutionAuditLogRepository(session)

    async def list_queue(
        self,
        *,
        status_filter: str | None = "PENDING",
        page: int = 1,
        size: int = 20,
    ) -> tuple[Sequence[HitlApprovalQueue], int]:
        """List HITL approval queue items with pagination and status filtering."""
        skip = (page - 1) * size
        return await self.approval_repo.search(
            status=status_filter,
            skip=skip,
            limit=size,
        )

    async def get_item(self, approval_id: uuid.UUID) -> HitlApprovalQueue:
        """Fetch a single HITL approval queue item or raise ApprovalNotFoundError."""
        item = await self.approval_repo.get(approval_id)
        if item is None:
            raise ApprovalNotFoundError(
                f"HITL approval item with ID '{approval_id}' not found"
            )
        return item

    async def enqueue_from_agent_state(
        self,
        state: Mapping[str, Any],
        *,
        workflow_session_id: uuid.UUID | None = None,
        inquiry_id: uuid.UUID | None = None,
    ) -> HitlApprovalQueue:
        """Idempotently persist a PENDING HITL approval queue item from LangGraph AgentState (F11)."""
        task_id = str(state.get("task_id") or f"task-hitl-{uuid.uuid4().hex[:10]}")

        existing = await self.approval_repo.get_by_task_id(task_id)
        if existing is not None:
            return existing

        raw_acv = state.get("estimated_acv")
        try:
            deal_value = (
                raw_acv
                if isinstance(raw_acv, Decimal)
                else Decimal(str(raw_acv))
                if raw_acv is not None
                else Decimal("0.00")
            )
        except (InvalidOperation, ValueError, TypeError):
            deal_value = Decimal("0.00")

        effective_wf_id = workflow_session_id
        if effective_wf_id is None and state.get("workflow_session_id"):
            try:
                effective_wf_id = uuid.UUID(str(state["workflow_session_id"]))
            except (ValueError, TypeError):
                effective_wf_id = None

        inbound = state.get("inbound_email") or {}
        inbound_subject = (
            str(inbound.get("subject") or "").strip()
            if isinstance(inbound, Mapping)
            else ""
        )
        draft_subject = str(state.get("draft_subject") or "").strip() or (
            f"Re: {inbound_subject}" if inbound_subject else "Enterprise Proposal"
        )
        draft_body = str(state.get("draft_response") or "").strip() or (
            "Draft proposal pending operator review."
        )

        raw_reasons = state.get("hitl_reasons") or []
        trigger_reasons = [str(r) for r in raw_reasons if str(r).strip()]

        raw_citations = state.get("citations") or []
        cited_sources: list[dict[str, Any]] = []
        for item_cit in raw_citations:
            if isinstance(item_cit, Mapping):
                cited_sources.append(dict(item_cit))
            elif isinstance(item_cit, str) and item_cit.strip():
                cited_sources.append({"citation_str": item_cit.strip()})

        queue_item = HitlApprovalQueue(
            task_id=task_id,
            workflow_session_id=effective_wf_id,
            inquiry_id=inquiry_id,
            deal_value_estimate=deal_value,
            trigger_reasons=trigger_reasons,
            proposed_draft_subject=draft_subject,
            proposed_draft_body=draft_body,
            cited_sources=cited_sources,
            status="PENDING",
        )
        self.session.add(queue_item)
        await self.session.commit()
        await self.session.refresh(queue_item)

        logger.info(
            "Enqueued HITL approval queue item",
            extra={
                "task_id": task_id,
                "approval_id": str(queue_item.id),
                "deal_value_estimate": f"{deal_value:.2f}",
            },
        )
        return queue_item

    async def approve(
        self,
        *,
        approval_id: uuid.UUID,
        actor: str,
        notes: str | None = None,
        trace_id: str | None = None,
    ) -> HitlApprovalQueue:
        """Approve a pending HITL item and mark linked workflow for resumption."""
        return await self._resolve_pending_item(
            approval_id=approval_id,
            decision="APPROVED",
            actor=actor,
            notes=notes,
            trace_id=trace_id,
            workflow_status="RUNNING",
        )

    async def reject(
        self,
        *,
        approval_id: uuid.UUID,
        actor: str,
        reason: str,
        trace_id: str | None = None,
    ) -> HitlApprovalQueue:
        """Reject a pending HITL item and halt linked workflow dispatch."""
        return await self._resolve_pending_item(
            approval_id=approval_id,
            decision="REJECTED",
            actor=actor,
            notes=reason,
            trace_id=trace_id,
            workflow_status="REJECTED",
        )

    async def modify(
        self,
        *,
        approval_id: uuid.UUID,
        actor: str,
        revised_draft_text: str,
        revised_draft_subject: str | None = None,
        notes: str | None = None,
        trace_id: str | None = None,
    ) -> HitlApprovalQueue:
        """Save human-edited draft override on a pending HITL item and resume workflow."""
        return await self._resolve_pending_item(
            approval_id=approval_id,
            decision="MODIFIED",
            actor=actor,
            notes=notes,
            trace_id=trace_id,
            workflow_status="RUNNING",
            revised_draft_text=revised_draft_text,
            revised_draft_subject=revised_draft_subject,
        )

    async def _resolve_pending_item(
        self,
        *,
        approval_id: uuid.UUID,
        decision: str,
        actor: str,
        notes: str | None,
        trace_id: str | None,
        workflow_status: str,
        revised_draft_text: str | None = None,
        revised_draft_subject: str | None = None,
    ) -> HitlApprovalQueue:
        """Atomically transition a PENDING HITL item, sync workflow session, and append audit log."""
        item = await self.get_item(approval_id)

        # Anti-replay invariant (F11): only PENDING items may be resolved
        if item.status.upper() != "PENDING":
            raise ApprovalConflictError(
                f"HITL approval item '{item.task_id}' has already been resolved with status '{item.status}'"
            )

        item.status = decision
        item.assigned_operator_id = actor
        item.operator_notes = notes
        item.reviewed_at = datetime.now(timezone.utc)

        if revised_draft_text is not None:
            item.proposed_draft_body = revised_draft_text
        if revised_draft_subject is not None:
            item.proposed_draft_subject = revised_draft_subject

        # Synchronize linked WorkflowSession snapshot if present
        if item.workflow_session_id is not None:
            wf_session = await self.workflow_repo.get(item.workflow_session_id)
            if wf_session is not None:
                snapshot = dict(wf_session.state_snapshot or {})
                snapshot["hitl_status"] = decision
                snapshot["human_reviewer_id"] = actor
                snapshot["human_review_notes"] = notes
                if revised_draft_text is not None:
                    snapshot["human_edited_draft"] = revised_draft_text
                if revised_draft_subject is not None:
                    snapshot["draft_subject"] = revised_draft_subject
                wf_session.state_snapshot = snapshot
                wf_session.status = workflow_status

        await self.session.commit()
        await self.session.refresh(item)

        # Append immutable audit log entry (N5)
        await self.audit_repo.append(
            task_id=item.task_id,
            node_name="hitl_approval_api",
            agent_name="HumanOperator",
            tool_called=f"hitl_{decision.lower()}",
            input_payload={
                "approval_id": str(item.id),
                "has_draft_override": revised_draft_text is not None,
            },
            output_payload={
                "decision": decision,
                "actor": actor,
                "deal_value_estimate": f"{item.deal_value_estimate:.2f}",
                "notes": notes,
            },
            trace_id=trace_id,
            workflow_session_id=item.workflow_session_id,
        )

        logger.info(
            "HITL approval decision recorded",
            extra={
                "task_id": item.task_id,
                "approval_id": str(item.id),
                "decision": decision,
            },
        )
        return item

    async def expire_stale_items(
        self,
        *,
        now: datetime | None = None,
        expiry_hours: int | None = None,
        trace_id: str | None = None,
    ) -> list[HitlApprovalQueue]:
        """Auto-reject PENDING HITL items older than HITL_EXPIRY_HOURS and log to audit trail (N9)."""
        settings = get_settings()
        ttl_hours = (
            expiry_hours if expiry_hours is not None else settings.HITL_EXPIRY_HOURS
        )
        current_time = now or datetime.now(timezone.utc)
        cutoff = current_time - timedelta(hours=ttl_hours)

        pending_items, _ = await self.approval_repo.search(
            status="PENDING",
            skip=0,
            limit=500,
        )

        expired: list[HitlApprovalQueue] = []
        for item in pending_items:
            created = item.created_at
            if created is None:
                continue
            created_utc = (
                created.replace(tzinfo=timezone.utc)
                if created.tzinfo is None
                else created.astimezone(timezone.utc)
            )
            if created_utc > cutoff:
                continue

            item.status = "REJECTED"
            item.assigned_operator_id = "system:hitl_expiry"
            item.operator_notes = f"Auto-rejected after exceeding HITL_EXPIRY_HOURS ({ttl_hours}h) SLA (N9)."
            item.reviewed_at = current_time

            if item.workflow_session_id is not None:
                wf_session = await self.workflow_repo.get(item.workflow_session_id)
                if wf_session is not None:
                    snapshot = dict(wf_session.state_snapshot or {})
                    snapshot["hitl_status"] = "REJECTED"
                    snapshot["human_reviewer_id"] = "system:hitl_expiry"
                    snapshot["human_review_notes"] = item.operator_notes
                    wf_session.state_snapshot = snapshot
                    wf_session.status = "REJECTED"

            await self.audit_repo.append(
                task_id=item.task_id,
                node_name="hitl_expiry_sweep",
                agent_name="GovernancePolicyEngine",
                tool_called="hitl_auto_expire",
                input_payload={
                    "approval_id": str(item.id),
                    "expiry_hours": ttl_hours,
                },
                output_payload={
                    "decision": "REJECTED",
                    "reason": item.operator_notes,
                    "deal_value_estimate": f"{item.deal_value_estimate:.2f}",
                },
                trace_id=trace_id,
                workflow_session_id=item.workflow_session_id,
            )
            expired.append(item)

        if expired:
            await self.session.commit()
            for item in expired:
                await self.session.refresh(item)

        return expired
