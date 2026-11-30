"""Unified MemoryService coordinating four enterprise memory tiers (F18, N3).

Combines:
1. WORKING (Redis / Ephemeral graph state)
2. SEMANTIC (pgvector / Knowledge chunks & citations)
3. EPISODIC (PostgreSQL / Append-only interaction logs)
4. LONG_TERM (PostgreSQL / Rolling account dossiers)

Enforces cross-scope isolation invariants (CLAUDE.md §18.1).
"""

from typing import Any

from backend.app.core.logging import get_logger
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
    WorkingMemoryStore,
)
from memory.schemas import (
    AccountDossier,
    EpisodicMemoryRecord,
    MemoryScope,
    SemanticMemoryRecord,
    WorkingMemoryState,
    validate_memory_scope_isolation,
)

logger = get_logger(__name__)


class MemoryService:
    """Unified composite memory engine managing access across all four memory scopes."""

    def __init__(
        self,
        working: WorkingMemoryStore | None = None,
        semantic: SemanticMemoryStore | None = None,
        episodic: EpisodicMemoryStore | None = None,
        long_term: LongTermMemoryStore | None = None,
    ) -> None:
        self.working = working or InMemoryWorkingMemoryStore()
        self.semantic = semantic or InMemorySemanticMemoryStore()
        self.episodic = episodic or InMemoryEpisodicMemoryStore()
        self.long_term = long_term or InMemoryLongTermMemoryStore()

    # --- Working Memory Delegation ---

    async def get_working_state(self, task_id: str) -> WorkingMemoryState | None:
        """Fetch active session working memory state."""
        return await self.working.get_state(task_id)

    async def set_working_state(self, state: WorkingMemoryState) -> None:
        """Persist or update working memory state."""
        await self.working.set_state(state)

    async def delete_working_state(self, task_id: str) -> bool:
        """Purge ephemeral working state upon session completion."""
        return await self.working.delete_state(task_id)

    # --- Episodic Memory Operations ---

    async def update_episodic(
        self,
        task_id: str,
        inquiry_summary: str,
        account_domain: str | None = None,
        account_id: str | None = None,
        actions_taken: list[dict[str, Any]] | None = None,
        human_edits_applied: list[dict[str, Any]] | dict[str, Any] | None = None,
        outcome: str = "COMPLETED",
        citations_used: list[str] | None = None,
        sentiment: str | None = None,
        workflow_session_id: str | None = None,
    ) -> EpisodicMemoryRecord:
        """Record an immutable interaction log entry into episodic memory."""
        record = EpisodicMemoryRecord(
            task_id=task_id,
            workflow_session_id=workflow_session_id,
            account_id=account_id,
            account_domain=account_domain,
            inquiry_summary=inquiry_summary,
            actions_taken=actions_taken or [],
            human_edits_applied=human_edits_applied,
            outcome=outcome,
            citations_used=citations_used or [],
            sentiment=sentiment,
        )

        record_id = await self.episodic.append_episode(record)
        logger.info(
            "Appended episodic memory record",
            extra={
                "task_id": task_id,
                "record_id": record_id,
                "account_domain": account_domain,
                "outcome": outcome,
            },
        )
        return record

    # --- Long-Term Memory & Dossier Operations ---

    async def get_account_dossier(self, domain: str) -> AccountDossier | None:
        """Retrieve rolling account dossier by company domain."""
        return await self.long_term.get_dossier(domain)

    async def update_long_term(
        self,
        domain: str,
        company_name: str | None = None,
        industry: str | None = None,
        headcount_range: str | None = None,
        tier: str | None = None,
        assigned_ae_id: str | None = None,
        interaction_note: str | None = None,
        sentiment: str | None = None,
        agreed_constraints: dict[str, Any] | None = None,
        preferred_tech_stack: list[str] | None = None,
        key_contacts: list[dict[str, Any]] | None = None,
        summary: str | None = None,
        explicit_permission: bool = True,
    ) -> AccountDossier:
        """Create or update rolling account dossier with relationship history.

        Validates cross-scope boundary invariants (CLAUDE.md §18.1).
        """
        validate_memory_scope_isolation(
            source_scope=MemoryScope.WORKING,
            target_scope=MemoryScope.LONG_TERM,
            explicit_permission=explicit_permission,
        )

        existing = await self.long_term.get_dossier(domain)
        if existing is None:
            dossier = AccountDossier(
                domain=domain,
                company_name=company_name or domain,
                industry=industry,
                headcount_range=headcount_range,
                tier=tier or "TIER_3_SELFSERVE",
                assigned_ae_id=assigned_ae_id,
                agreed_constraints=agreed_constraints or {},
                preferred_tech_stack=preferred_tech_stack or [],
                key_contacts=key_contacts or [],
                summary=summary,
            )
        else:
            dossier = existing
            if company_name:
                dossier.company_name = company_name
            if industry:
                dossier.industry = industry
            if headcount_range:
                dossier.headcount_range = headcount_range
            if tier:
                dossier.tier = tier
            if assigned_ae_id:
                dossier.assigned_ae_id = assigned_ae_id
            if summary:
                dossier.summary = summary
            if agreed_constraints:
                dossier.agreed_constraints.update(agreed_constraints)
            if preferred_tech_stack:
                for tech in preferred_tech_stack:
                    if tech not in dossier.preferred_tech_stack:
                        dossier.preferred_tech_stack.append(tech)
            if key_contacts:
                dossier.key_contacts = key_contacts

        if interaction_note:
            dossier.add_interaction(note=interaction_note, sentiment=sentiment)

        await self.long_term.save_dossier(dossier)
        logger.info(
            "Updated long-term account dossier",
            extra={"domain": domain, "interaction_count": dossier.interaction_count},
        )
        return dossier

    # --- Unified Recall ---

    async def recall(
        self,
        query: str,
        account_domain: str | None = None,
        top_k_semantic: int = 5,
        top_k_episodic: int = 5,
        include_dossier: bool = True,
    ) -> dict[str, Any]:
        """Perform unified recall across semantic, episodic, and long-term memory.

        Returns aggregated context object for LLM prompt grounding and decisioning.
        """
        # 1. Semantic search
        semantic_records: list[
            SemanticMemoryRecord
        ] = await self.semantic.search_semantic(query, top_k=top_k_semantic)

        citations = [rec.to_citation_token() for rec in semantic_records]

        # 2. Episodic search
        episodic_records: list[EpisodicMemoryRecord] = []
        if account_domain:
            episodic_records = await self.episodic.get_episodes_by_account(
                account_domain, limit=top_k_episodic
            )

        # 3. Account Dossier lookup
        dossier: AccountDossier | None = None
        if include_dossier and account_domain:
            dossier = await self.long_term.get_dossier(account_domain)

        return {
            "account_dossier": dossier,
            "semantic_records": semantic_records,
            "episodic_records": episodic_records,
            "citations": citations,
        }
