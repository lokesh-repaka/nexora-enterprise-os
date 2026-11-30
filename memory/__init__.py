"""Memory system package providing schemas and protocols across four tiers (F18).

Scopes:
- WORKING: Redis checkpointer and ephemeral node state.
- SEMANTIC: pgvector knowledge embeddings and organizational collateral.
- EPISODIC: PostgreSQL append-only interaction and human edit logs.
- LONG_TERM: PostgreSQL rolling account dossiers and relationship constraints.
"""

from memory.in_memory import (
    InMemoryEpisodicMemoryStore,
    InMemoryLongTermMemoryStore,
    InMemorySemanticMemoryStore,
    InMemoryWorkingMemoryStore,
)
from memory.protocols import (
    EpisodicMemoryStore,
    LongTermMemoryStore,
    SemanticMemoryStore,
    UnifiedMemoryStore,
    WorkingMemoryStore,
)
from memory.schemas import (
    AccountDossier,
    EpisodicMemoryRecord,
    MemoryScope,
    MemoryScopeViolationError,
    SemanticMemoryRecord,
    WorkingMemoryState,
    validate_memory_scope_isolation,
)

__all__ = [
    "AccountDossier",
    "EpisodicMemoryRecord",
    "EpisodicMemoryStore",
    "InMemoryEpisodicMemoryStore",
    "InMemoryLongTermMemoryStore",
    "InMemorySemanticMemoryStore",
    "InMemoryWorkingMemoryStore",
    "LongTermMemoryStore",
    "MemoryScope",
    "MemoryScopeViolationError",
    "SemanticMemoryRecord",
    "SemanticMemoryStore",
    "UnifiedMemoryStore",
    "WorkingMemoryState",
    "WorkingMemoryStore",
    "validate_memory_scope_isolation",
]
