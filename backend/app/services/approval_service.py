"""Human-in-the-Loop (HITL) Approval Service (Phase 11 Task P11-1).

Enforces:
- Strict layering: api -> services -> repositories -> models.
- Anti-replay invariant: One-time PENDING -> APPROVED / REJECTED / MODIFIED transitions.
- Linked WorkflowSession state synchronization for downstream LangGraph resumption.
- Strictly append-only ExecutionAuditLog recording for every human decision (N5).
"""

import uuid
from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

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
