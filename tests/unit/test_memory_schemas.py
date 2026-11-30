"""Unit tests for Four-Scope Memory Schemas and Protocols (Phase 8 Task P8-1).

Proves F18: Persist working state, episodic history, and long-term account memory across sessions.
Enforces:
1. Four distinct memory scopes: WORKING (Redis), SEMANTIC (pgvector), EPISODIC (PostgreSQL), and LONG_TERM (PostgreSQL + pgvector).
2. Cross-scope isolation: working and long-term memory scopes cannot be mixed cross-session without explicit permission.
3. Strict protocol typing: WorkingMemoryStore, SemanticMemoryStore, EpisodicMemoryStore, and LongTermMemoryStore.
4. 100% offline in-memory reference implementations.
"""

import pytest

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
    MemoryScopeViolationError,
    SemanticMemoryRecord,
    WorkingMemoryState,
    validate_memory_scope_isolation,
)


def test_memory_scopes_enumeration():
    """Verify four distinct enterprise memory scopes exist and are typed."""
    assert MemoryScope.WORKING == "working"
    assert MemoryScope.SEMANTIC == "semantic"
    assert MemoryScope.EPISODIC == "episodic"
    assert MemoryScope.LONG_TERM == "long_term"


def test_working_memory_schema_and_lifecycle():
    """Verify WorkingMemoryState validates, updates, and serializes transient graph state."""
    state = WorkingMemoryState(
        task_id="task-work-001",
        session_id="wf-session-001",
        current_node="research_enrichment",
        checkpoint_id="chk-001",
        state_snapshot={"lead_score": 88.0, "prospect_email": "vp@techcorp.com"},
        scratchpad={"tavily_searches": 2},
    )

    assert state.task_id == "task-work-001"
    assert state.current_node == "research_enrichment"
    assert state.state_snapshot["lead_score"] == 88.0
    assert state.ttl_seconds > 0

    # Partial state update
    state.update_state({"lead_tier": "TIER_1_ENTERPRISE", "hitl_required": True})
    assert state.state_snapshot["lead_tier"] == "TIER_1_ENTERPRISE"
    assert state.state_snapshot["hitl_required"] is True
    assert state.state_snapshot["lead_score"] == 88.0

    # Serialization
    serialized = state.to_dict()
    assert serialized["task_id"] == "task-work-001"
    assert serialized["state_snapshot"]["lead_tier"] == "TIER_1_ENTERPRISE"


def test_semantic_memory_schema_and_citations():
    """Verify SemanticMemoryRecord stores vector chunks with canonical citation formatting."""
    record = SemanticMemoryRecord(
        content="TechOps Corp enforces SOC-2 Type II compliance and AES-256 encryption.",
        doc_id="compliance_soc2",
        section="security_controls",
        score=0.94,
        metadata={"category": "compliance", "encryption": "AES-256"},
    )

    assert record.id is not None
    assert record.score == 0.94
    assert record.to_citation_token() == "[compliance_soc2:security_controls]"


def test_episodic_memory_schema():
    """Verify EpisodicMemoryRecord captures completed interactions and human edits."""
    episode = EpisodicMemoryRecord(
        task_id="task-ep-001",
        workflow_session_id="wf-ep-001",
        account_domain="techcorp.com",
        inquiry_summary="VP of Engineering inquired about SOC-2 and Okta SCIM integration.",
        actions_taken=[
            {"node": "research_enrichment", "tool": "tavily_search"},
            {"node": "crm_lookup", "result": "net_new"},
        ],
        human_edits_applied={
            "modified_fields": ["email_body"],
            "reviewer": "operator@techopscorp.com",
        },
        outcome="COMPLETED",
        citations_used=[
            "[compliance_soc2:security_controls]",
            "[pricing_rate_card:tier_1]",
        ],
        sentiment="POSITIVE",
    )

    assert episode.task_id == "task-ep-001"
    assert episode.account_domain == "techcorp.com"
    assert episode.outcome == "COMPLETED"
    assert len(episode.actions_taken) == 2
    assert "[compliance_soc2:security_controls]" in episode.citations_used


def test_long_term_account_dossier_schema():
    """Verify AccountDossier rolling history, agreed constraints, and tech stack tracking."""
    dossier = AccountDossier(
        domain="techcorp.com",
        company_name="TechCorp International",
        industry="Enterprise Software",
        headcount_range="500-1000",
        tier="TIER_1_ENTERPRISE",
        assigned_ae_id="ae-sarah-101",
        agreed_constraints={"custom_discount": "0%", "sla": "99.99%"},
        preferred_tech_stack=["Okta", "AWS", "Datadog", "Salesforce"],
        rolling_notes=["Initial inquiry processed autonomously."],
    )

    assert dossier.domain == "techcorp.com"
    assert dossier.tier == "TIER_1_ENTERPRISE"
    assert dossier.interaction_count == 0
    assert "Okta" in dossier.preferred_tech_stack

    # Record new interaction
    dossier.add_interaction(
        note="Meeting scheduled with VP of Engineering for Thursday 2pm EST.",
        sentiment="HEALTHY",
    )
    assert dossier.interaction_count == 1
    assert dossier.relationship_health == "HEALTHY"
    assert len(dossier.rolling_notes) == 2
    assert dossier.last_contacted_at is not None


def test_cross_scope_isolation_invariant():
    """Enforce CLAUDE.md §18.1 invariant: working and long-term memory scopes cannot leak cross-session."""
    # Permitted transitions within same scope
    validate_memory_scope_isolation(MemoryScope.WORKING, MemoryScope.WORKING)
    validate_memory_scope_isolation(MemoryScope.LONG_TERM, MemoryScope.LONG_TERM)

    # Disallowed unprompted cross-scope leakage from transient working state directly into persistent account dossier
    with pytest.raises(MemoryScopeViolationError, match="Cross-scope memory promotion"):
        validate_memory_scope_isolation(
            source_scope=MemoryScope.WORKING,
            target_scope=MemoryScope.LONG_TERM,
            explicit_permission=False,
        )

    # Explicit promotion allowed when flagged by workflow governance
    validate_memory_scope_isolation(
        source_scope=MemoryScope.WORKING,
        target_scope=MemoryScope.LONG_TERM,
        explicit_permission=True,
    )


def test_memory_protocols_conformance():
    """Verify in-memory stores satisfy runtime checkable Protocols."""
    working_store = InMemoryWorkingMemoryStore()
    semantic_store = InMemorySemanticMemoryStore()
    episodic_store = InMemoryEpisodicMemoryStore()
    long_term_store = InMemoryLongTermMemoryStore()

    assert isinstance(working_store, WorkingMemoryStore)
    assert isinstance(semantic_store, SemanticMemoryStore)
    assert isinstance(episodic_store, EpisodicMemoryStore)
    assert isinstance(long_term_store, LongTermMemoryStore)


@pytest.mark.asyncio
async def test_in_memory_stores_end_to_end_operations():
    """Verify all four memory stores execute CRUD operations correctly offline."""
    # 1. Working Memory Store (Redis simulation)
    working_store = InMemoryWorkingMemoryStore()
    state = WorkingMemoryState(task_id="task-store-100", current_node="classify_triage")
    await working_store.set_state(state)

    loaded_state = await working_store.get_state("task-store-100")
    assert loaded_state is not None
    assert loaded_state.current_node == "classify_triage"

    deleted = await working_store.delete_state("task-store-100")
    assert deleted is True
    assert await working_store.get_state("task-store-100") is None

    # 2. Semantic Memory Store (Vector DB simulation)
    semantic_store = InMemorySemanticMemoryStore()
    chunk1 = SemanticMemoryRecord(
        content="Pricing Tier 1 Enterprise annual fee is $48,000.",
        doc_id="pricing_rate_card",
        section="tier_1",
        score=0.92,
    )
    chunk2 = SemanticMemoryRecord(
        content="SOC-2 compliance certification is renewed annually.",
        doc_id="compliance_soc2",
        section="audit_scope",
        score=0.85,
    )
    await semantic_store.store_chunk(chunk1)
    await semantic_store.store_chunk(chunk2)

    results = await semantic_store.search_semantic("Pricing", top_k=2)
    assert len(results) > 0
    assert results[0].doc_id == "pricing_rate_card"

    # 3. Episodic Memory Store (PostgreSQL log simulation)
    episodic_store = InMemoryEpisodicMemoryStore()
    episode = EpisodicMemoryRecord(
        task_id="task-ep-999",
        account_domain="acme.corp",
        inquiry_summary="Requested custom SLA terms.",
        outcome="ESCALATED",
    )
    await episodic_store.append_episode(episode)

    retrieved_ep = await episodic_store.get_episode_by_task_id("task-ep-999")
    assert retrieved_ep is not None
    assert retrieved_ep.outcome == "ESCALATED"

    acme_episodes = await episodic_store.get_episodes_by_account("acme.corp")
    assert len(acme_episodes) == 1

    # 4. Long-Term Memory Store (PostgreSQL account dossier simulation)
    long_term_store = InMemoryLongTermMemoryStore()
    dossier = AccountDossier(
        domain="acme.corp",
        company_name="Acme Corporation",
        tier="TIER_2_MIDMARKET",
    )
    await long_term_store.save_dossier(dossier)

    loaded_dossier = await long_term_store.get_dossier("acme.corp")
    assert loaded_dossier is not None
    assert loaded_dossier.company_name == "Acme Corporation"
    assert loaded_dossier.tier == "TIER_2_MIDMARKET"
