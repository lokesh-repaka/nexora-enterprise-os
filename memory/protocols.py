"""Abstract protocol interfaces for the four memory tiers (F18, N3).

Allows polymorphic substitution across in-memory mock adapters (offline pytest)
and live multi-cloud infrastructure (Redis, PostgreSQL, pgvector/Qdrant).
"""

from typing import Protocol, runtime_checkable

from memory.schemas import (
    AccountDossier,
    EpisodicMemoryRecord,
    SemanticMemoryRecord,
    WorkingMemoryState,
)


@runtime_checkable
class WorkingMemoryStore(Protocol):
    """Protocol for fast, ephemeral graph state and checkpointer persistence (Redis)."""

    async def get_state(self, task_id: str) -> WorkingMemoryState | None:
        """Fetch working memory state by task ID."""
        ...

    async def set_state(self, state: WorkingMemoryState) -> None:
        """Persist or update working memory state."""
        ...

    async def delete_state(self, task_id: str) -> bool:
        """Purge ephemeral working state upon session termination."""
        ...


@runtime_checkable
class SemanticMemoryStore(Protocol):
    """Protocol for semantic vector search over organizational knowledge chunks (pgvector/Qdrant)."""

    async def store_chunk(self, record: SemanticMemoryRecord) -> str:
        """Store a semantic knowledge chunk and return its unique identifier."""
        ...

    async def search_semantic(
        self,
        query: str,
        top_k: int = 5,
        min_score: float = 0.0,
    ) -> list[SemanticMemoryRecord]:
        """Perform similarity search over semantic memory records."""
        ...


@runtime_checkable
class EpisodicMemoryStore(Protocol):
    """Protocol for immutable, append-only logs of completed customer interactions (PostgreSQL)."""

    async def append_episode(self, episode: EpisodicMemoryRecord) -> str:
        """Append an episodic interaction log record and return its ID."""
        ...

    async def get_episode_by_task_id(self, task_id: str) -> EpisodicMemoryRecord | None:
        """Retrieve episodic memory record by task ID."""
        ...

    async def get_episodes_by_account(
        self,
        account_domain: str,
        limit: int = 20,
    ) -> list[EpisodicMemoryRecord]:
        """Retrieve chronological history of interactions with an account."""
        ...


@runtime_checkable
class LongTermMemoryStore(Protocol):
    """Protocol for persistent account dossiers and customer relationship profiles (PostgreSQL)."""

    async def get_dossier(self, domain: str) -> AccountDossier | None:
        """Retrieve account dossier by company domain."""
        ...

    async def save_dossier(self, dossier: AccountDossier) -> None:
        """Create or update rolling account dossier."""
        ...


@runtime_checkable
class UnifiedMemoryStore(Protocol):
    """Unified composite interface coordinating across all four memory scopes."""

    working: WorkingMemoryStore
    semantic: SemanticMemoryStore
    episodic: EpisodicMemoryStore
    long_term: LongTermMemoryStore
