"""In-memory offline reference implementations of memory store protocols (N1, N4).

Enables 100% offline unit testing with zero external network or database dependencies.
"""

import uuid
from collections import defaultdict

from memory.schemas import (
    AccountDossier,
    EpisodicMemoryRecord,
    SemanticMemoryRecord,
    WorkingMemoryState,
)


class InMemoryWorkingMemoryStore:
    """In-memory dictionary-backed working memory store simulating Redis."""

    def __init__(self) -> None:
        self._store: dict[str, WorkingMemoryState] = {}

    async def get_state(self, task_id: str) -> WorkingMemoryState | None:
        """Fetch working memory state by task ID."""
        return self._store.get(task_id)

    async def set_state(self, state: WorkingMemoryState) -> None:
        """Persist or update working memory state."""
        self._store[state.task_id] = state

    async def delete_state(self, task_id: str) -> bool:
        """Purge ephemeral working state."""
        if task_id in self._store:
            del self._store[task_id]
            return True
        return False

    def clear(self) -> None:
        """Clear all stored state."""
        self._store.clear()


class InMemorySemanticMemoryStore:
    """In-memory semantic store with keyword / token similarity search."""

    def __init__(self) -> None:
        self._records: list[SemanticMemoryRecord] = []

    async def store_chunk(self, record: SemanticMemoryRecord) -> str:
        """Store a semantic knowledge chunk."""
        if not record.id:
            record.id = str(uuid.uuid4())
        self._records.append(record)
        return record.id

    async def search_semantic(
        self,
        query: str,
        top_k: int = 5,
        min_score: float = 0.0,
    ) -> list[SemanticMemoryRecord]:
        """Perform simple word-overlap similarity search simulating dense vector search."""
        query_words = set(query.lower().split())
        scored_records: list[tuple[float, SemanticMemoryRecord]] = []

        for r in self._records:
            content_words = set(r.content.lower().split())
            if not query_words:
                sim = r.score or 0.5
            else:
                overlap = len(query_words.intersection(content_words))
                sim = overlap / len(query_words) if query_words else 0.0
                if r.score > 0:
                    sim = (sim + r.score) / 2.0

            if sim >= min_score:
                scored_records.append((sim, r))

        scored_records.sort(key=lambda x: x[0], reverse=True)
        return [r for _, r in scored_records[:top_k]]

    def clear(self) -> None:
        """Clear all stored chunks."""
        self._records.clear()


class InMemoryEpisodicMemoryStore:
    """In-memory append-only episodic interaction store simulating PostgreSQL session logs."""

    def __init__(self) -> None:
        self._by_id: dict[str, EpisodicMemoryRecord] = {}
        self._by_task_id: dict[str, EpisodicMemoryRecord] = {}
        self._by_account: dict[str, list[EpisodicMemoryRecord]] = defaultdict(list)

    async def append_episode(self, episode: EpisodicMemoryRecord) -> str:
        """Append an episodic interaction log record."""
        self._by_id[episode.id] = episode
        self._by_task_id[episode.task_id] = episode
        if episode.account_domain:
            self._by_account[episode.account_domain].append(episode)
        return episode.id

    async def get_episode_by_task_id(self, task_id: str) -> EpisodicMemoryRecord | None:
        """Retrieve episodic memory record by task ID."""
        return self._by_task_id.get(task_id)

    async def get_episodes_by_account(
        self,
        account_domain: str,
        limit: int = 20,
    ) -> list[EpisodicMemoryRecord]:
        """Retrieve chronological history of interactions with an account."""
        episodes = self._by_account.get(account_domain, [])
        return episodes[-limit:]

    def clear(self) -> None:
        """Clear all episodic records."""
        self._by_id.clear()
        self._by_task_id.clear()
        self._by_account.clear()


class InMemoryLongTermMemoryStore:
    """In-memory account dossier store simulating PostgreSQL accounts table."""

    def __init__(self) -> None:
        self._dossiers: dict[str, AccountDossier] = {}

    async def get_dossier(self, domain: str) -> AccountDossier | None:
        """Retrieve account dossier by company domain."""
        return self._dossiers.get(domain)

    async def save_dossier(self, dossier: AccountDossier) -> None:
        """Create or update rolling account dossier."""
        self._dossiers[dossier.domain] = dossier

    def clear(self) -> None:
        """Clear all dossiers."""
        self._dossiers.clear()
