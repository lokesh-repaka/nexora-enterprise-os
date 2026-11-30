"""Data models and schemas for the four-tier enterprise memory architecture (F18).

Four separated memory scopes:
1. WORKING: Transient session and LangGraph checkpoint state (Redis).
2. SEMANTIC: High-dimensional vector embeddings, knowledge chunks, and org facts (pgvector).
3. EPISODIC: Structured logs of completed/interrupted workflow interactions and human edits (PostgreSQL).
4. LONG_TERM: Rolling account dossiers, firmographics, and agreed relationship constraints (PostgreSQL + pgvector).

Enforces CLAUDE.md §18.1 invariant:
Working and long-term memory scopes must never be mixed or accessed cross-session without explicit permission.
"""

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class MemoryScope(str, enum.Enum):
    """Enumeration of the four enterprise memory tiers."""

    WORKING = "working"
    SEMANTIC = "semantic"
    EPISODIC = "episodic"
    LONG_TERM = "long_term"


class MemoryScopeViolationError(ValueError):
    """Raised when an illegal cross-scope memory leakage or promotion occurs without permission."""


def validate_memory_scope_isolation(
    source_scope: MemoryScope,
    target_scope: MemoryScope,
    explicit_permission: bool = False,
) -> None:
    """Validate cross-scope boundary invariants (CLAUDE.md §18.1).

    Working state is strictly isolated per session/task. Promoting transient working state
    directly into long-term or episodic stores requires explicit permission from workflow governance.
    """
    if source_scope == target_scope:
        return

    # Working memory cannot leak into long-term memory or episodic memory across sessions
    if (
        source_scope == MemoryScope.WORKING
        and target_scope in {MemoryScope.LONG_TERM, MemoryScope.EPISODIC}
        and not explicit_permission
    ):
        raise MemoryScopeViolationError(
            f"Cross-scope memory promotion from '{source_scope.value}' to '{target_scope.value}' "
            "is strictly forbidden without explicit workflow governance permission."
        )


# --- 1. Working Memory Schema (Redis / Graph State) ---


class WorkingMemoryState(BaseModel):
    """Short-term ephemeral session state and LangGraph node scratchpad (FR-MEM-01)."""

    task_id: str
    session_id: str | None = None
    current_node: str | None = None
    checkpoint_id: str | None = None
    state_snapshot: dict[str, Any] = Field(default_factory=dict)
    scratchpad: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ttl_seconds: int = 86400 * 3  # 3 days default retention for active checkpoints

    def update_state(self, partial_state: dict[str, Any]) -> None:
        """Update snapshot with partial state dictionary."""
        self.state_snapshot.update(partial_state)
        self.updated_at = datetime.now(timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        """Convert working memory state to serializable dictionary."""
        return self.model_dump(mode="json")


# --- 2. Semantic Memory Schema (pgvector / Knowledge Chunks) ---


class SemanticMemoryRecord(BaseModel):
    """Semantic knowledge chunk and vector embedding representation (F6, F18)."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str
    embedding: list[float] | None = None
    doc_id: str | None = None
    section: str | None = None
    score: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_citation_token(self) -> str:
        """Format canonical citation token [DocID:Section]."""
        doc = self.doc_id or "unknown_doc"
        sec = self.section or "general"
        return f"[{doc}:{sec}]"


# --- 3. Episodic Memory Schema (PostgreSQL Session Logs) ---


class EpisodicMemoryRecord(BaseModel):
    """Historical interaction record of a completed or paused workflow session (FR-MEM-02)."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_id: str
    workflow_session_id: str | None = None
    account_id: str | None = None
    account_domain: str | None = None
    inquiry_summary: str
    actions_taken: list[dict[str, Any]] = Field(default_factory=list)
    human_edits_applied: list[dict[str, Any]] | dict[str, Any] | None = None
    outcome: str = "COMPLETED"  # COMPLETED, ESCALATED, REJECTED, DISQUALIFIED
    citations_used: list[str] = Field(default_factory=list)
    sentiment: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        """Convert episodic memory record to serializable dictionary."""
        return self.model_dump(mode="json")


# --- 4. Long-Term Memory Schema (PostgreSQL Account Dossier) ---


class AccountDossier(BaseModel):
    """Rolling enterprise customer dossier maintaining relationship constraints and history (FR-MEM-03)."""

    account_id: str | None = None
    domain: str
    company_name: str
    industry: str | None = None
    headcount_range: str | None = None
    tier: str = "TIER_3_SELFSERVE"
    assigned_ae_id: str | None = None
    interaction_count: int = 0
    last_contacted_at: datetime | None = None
    relationship_health: str = (
        "NEUTRAL"  # EXCELLENT, HEALTHY, NEUTRAL, AT_RISK, CHURNED
    )
    rolling_notes: list[str] = Field(default_factory=list)
    agreed_constraints: dict[str, Any] = Field(default_factory=dict)
    preferred_tech_stack: list[str] = Field(default_factory=list)
    key_contacts: list[dict[str, Any]] = Field(default_factory=list)
    summary: str | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def add_interaction(
        self,
        note: str,
        sentiment: str | None = None,
        contacts_involved: list[str] | None = None,
    ) -> None:
        """Record an interaction event into the long-term dossier."""
        self.rolling_notes.append(note)
        self.interaction_count += 1
        now = datetime.now(timezone.utc)
        self.last_contacted_at = now
        self.updated_at = now
        if sentiment:
            self.relationship_health = sentiment

    def to_dict(self) -> dict[str, Any]:
        """Convert account dossier to serializable dictionary."""
        return self.model_dump(mode="json")
