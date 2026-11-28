"""SQLAlchemy 2.0 models package.

Exposes all persistent domain models and Base.
"""

from backend.app.models.account import Account, Contact
from backend.app.models.approval import HitlApprovalQueue
from backend.app.models.audit import ExecutionAuditLog
from backend.app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from backend.app.models.workflow import InboundInquiry, WorkflowSession

__all__ = [
    "Account",
    "Base",
    "Contact",
    "ExecutionAuditLog",
    "HitlApprovalQueue",
    "InboundInquiry",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "WorkflowSession",
]
