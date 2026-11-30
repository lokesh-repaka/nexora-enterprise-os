"""Unit tests for Unified MemoryService (Phase 8 Task P8-3).

Proves F18: Persist working state, episodic history, and long-term account memory across sessions.
Enforces:
1. Unified composite interface across Working, Semantic, Episodic, and Long-Term memory tiers.
2. Cross-scope isolation validation during memory promotion.
3. Structured recall querying across semantic chunks, episodic logs, and account dossiers.
4. 100% offline pytest execution with zero external network dependencies.
"""

import pytest

from memory.in_memory import (
    InMemoryEpisodicMemoryStore,
    InMemoryLongTermMemoryStore,
    InMemorySemanticMemoryStore,
    InMemoryWorkingMemoryStore,
)
from memory.schemas import (
    AccountDossier,
    EpisodicMemoryRecord,
    MemoryScopeViolationError,
    SemanticMemoryRecord,
    WorkingMemoryState,
)
from memory.service import MemoryService


@pytest.fixture
def memory_service() -> MemoryService:
    """Fixture initializing MemoryService backed by offline in-memory stores."""
    return MemoryService(
        working=InMemoryWorkingMemoryStore(),
        semantic=InMemorySemanticMemoryStore(),
        episodic=InMemoryEpisodicMemoryStore(),
        long_term=InMemoryLongTermMemoryStore(),
    )


@pytest.mark.asyncio
async def test_get_account_dossier_not_found(memory_service: MemoryService):
    """Verify get_account_dossier returns None when account domain does not exist."""
    dossier = await memory_service.get_account_dossier("unknown-domain.com")
    assert dossier is None


@pytest.mark.asyncio
async def test_update_long_term_creation_and_retrieval(memory_service: MemoryService):
    """Verify update_long_term creates and updates account dossiers with relationship tracking."""
    dossier = await memory_service.update_long_term(
        domain="techopscorp.com",
        company_name="TechOps Corp",
        industry="Enterprise DevOps & Operations",
        headcount_range="500-1000",
        tier="TIER_1_ENTERPRISE",
        assigned_ae_id="ae-sarah-101",
        interaction_note="Inbound inquiry received for SOC-2 and Okta SCIM integration.",
        sentiment="HEALTHY",
        agreed_constraints={"custom_discount": "0%", "sla": "99.99%"},
        preferred_tech_stack=["Okta", "AWS", "Datadog"],
        key_contacts=[{"name": "Alice Smith", "title": "VP of Engineering"}],
        summary="Strategic enterprise account inquiring about automated ops.",
    )

    assert isinstance(dossier, AccountDossier)
    assert dossier.domain == "techopscorp.com"
    assert dossier.company_name == "TechOps Corp"
    assert dossier.tier == "TIER_1_ENTERPRISE"
    assert dossier.interaction_count == 1
    assert dossier.relationship_health == "HEALTHY"
    assert (
        "Inbound inquiry received for SOC-2 and Okta SCIM integration."
        in dossier.rolling_notes
    )
    assert dossier.agreed_constraints["sla"] == "99.99%"
    assert "Okta" in dossier.preferred_tech_stack
    assert len(dossier.key_contacts) == 1

    # Verify retrieval
    retrieved = await memory_service.get_account_dossier("techopscorp.com")
    assert retrieved is not None
    assert retrieved.company_name == "TechOps Corp"
    assert retrieved.interaction_count == 1


@pytest.mark.asyncio
async def test_update_long_term_incremental_update(memory_service: MemoryService):
    """Verify update_long_term incrementally updates existing dossier notes and attributes."""
    # Initial creation
    await memory_service.update_long_term(
        domain="acme.corp",
        company_name="Acme Corp",
        tier="TIER_2_MIDMARKET",
    )

    # Second interaction update
    updated = await memory_service.update_long_term(
        domain="acme.corp",
        interaction_note="Follow-up call completed with Director of Ops.",
        sentiment="EXCELLENT",
        agreed_constraints={"payment_terms": "Net 30"},
        preferred_tech_stack=["GCP", "Kubernetes"],
    )

    assert updated.interaction_count == 1
    assert updated.relationship_health == "EXCELLENT"
    assert updated.agreed_constraints["payment_terms"] == "Net 30"
    assert "Kubernetes" in updated.preferred_tech_stack
    assert len(updated.rolling_notes) == 1


@pytest.mark.asyncio
async def test_update_long_term_isolation_policy(memory_service: MemoryService):
    """Verify update_long_term raises MemoryScopeViolationError if explicit_permission is False."""
    with pytest.raises(MemoryScopeViolationError, match="Cross-scope memory promotion"):
        await memory_service.update_long_term(
            domain="restricted.com",
            company_name="Restricted Inc",
            explicit_permission=False,
        )


@pytest.mark.asyncio
async def test_update_episodic_log(memory_service: MemoryService):
    """Verify update_episodic logs interaction episode into PostgreSQL episodic memory."""
    episode = await memory_service.update_episodic(
        task_id="task-ep-101",
        inquiry_summary="VP of Engineering inquired about SOC-2 audit report.",
        account_domain="techopscorp.com",
        account_id="acc-999",
        actions_taken=[
            {"node": "intake_classify", "result": "INQUIRY"},
            {"node": "knowledge_retrieval", "citations": ["compliance:soc2"]},
        ],
        human_edits_applied={"modified_body": True, "reviewer": "op-user-1"},
        outcome="COMPLETED",
        citations_used=["[compliance:soc2_summary:scope]"],
        sentiment="POSITIVE",
    )

    assert isinstance(episode, EpisodicMemoryRecord)
    assert episode.task_id == "task-ep-101"
    assert episode.account_domain == "techopscorp.com"
    assert episode.outcome == "COMPLETED"
    assert len(episode.actions_taken) == 2
    assert "[compliance:soc2_summary:scope]" in episode.citations_used

    # Retrieve via episodic store directly
    episodes = await memory_service.episodic.get_episodes_by_account("techopscorp.com")
    assert len(episodes) == 1
    assert episodes[0].task_id == "task-ep-101"


@pytest.mark.asyncio
async def test_recall_unified_query(memory_service: MemoryService):
    """Verify recall() aggregates semantic knowledge chunks, episodic history, and account dossier."""
    domain = "techopscorp.com"

    # 1. Seed semantic knowledge
    chunk1 = SemanticMemoryRecord(
        doc_id="compliance_soc2",
        section="security",
        content="TechOps Corp maintains annual SOC-2 Type II certification.",
        score=0.95,
    )
    chunk2 = SemanticMemoryRecord(
        doc_id="pricing_card",
        section="tier_1",
        content="Enterprise tier includes dedicated AE and 99.99% uptime SLA.",
        score=0.90,
    )
    await memory_service.semantic.store_chunk(chunk1)
    await memory_service.semantic.store_chunk(chunk2)

    # 2. Seed long-term account dossier
    await memory_service.update_long_term(
        domain=domain,
        company_name="TechOps Corp",
        tier="TIER_1_ENTERPRISE",
        interaction_note="Previous inquiry resolved with enterprise rate card.",
    )

    # 3. Seed episodic interaction history
    await memory_service.update_episodic(
        task_id="task-prev-001",
        account_domain=domain,
        inquiry_summary="Asked for SOC-2 report and pricing.",
        outcome="COMPLETED",
    )

    # 4. Perform unified recall
    recall_result = await memory_service.recall(
        query="SOC-2 compliance enterprise pricing",
        account_domain=domain,
        top_k_semantic=5,
        top_k_episodic=5,
    )

    assert isinstance(recall_result, dict)
    assert "account_dossier" in recall_result
    assert "semantic_records" in recall_result
    assert "episodic_records" in recall_result
    assert "citations" in recall_result

    # Dossier check
    dossier = recall_result["account_dossier"]
    assert dossier is not None
    assert dossier.company_name == "TechOps Corp"

    # Semantic check
    semantic_records = recall_result["semantic_records"]
    assert len(semantic_records) >= 1

    # Citations check
    citations = recall_result["citations"]
    assert "[compliance_soc2:security]" in citations

    # Episodic check
    episodic_records = recall_result["episodic_records"]
    assert len(episodic_records) == 1
    assert episodic_records[0].task_id == "task-prev-001"


@pytest.mark.asyncio
async def test_working_memory_operations(memory_service: MemoryService):
    """Verify set_working_state, get_working_state, and delete_working_state operations."""
    state = WorkingMemoryState(
        task_id="task-work-777",
        current_node="intake_classify",
        state_snapshot={"email": "prospect@client.com", "lead_score": 85.0},
    )

    await memory_service.set_working_state(state)

    retrieved = await memory_service.get_working_state("task-work-777")
    assert retrieved is not None
    assert retrieved.current_node == "intake_classify"
    assert retrieved.state_snapshot["lead_score"] == 85.0

    deleted = await memory_service.delete_working_state("task-work-777")
    assert deleted is True

    retrieved_after_del = await memory_service.get_working_state("task-work-777")
    assert retrieved_after_del is None


@pytest.mark.asyncio
async def test_memory_persistence_across_sessions(memory_service: MemoryService):
    """Proves F18: Persist working state, episodic history, and long-term account memory across sessions.

    Session 1:
      - Stores ephemeral working state during graph traversal.
      - Commits episodic record upon completion with human edits and actions.
      - Updates long-term account dossier with agreed constraints and relationship health.
      - Purges ephemeral working state.
    Session 2:
      - Validates working state isolation (session 1 state is clean).
      - Executes unified recall across domains, successfully recovering session 1 constraints,
        dossier, and past interaction history without prompt pollution.
      - Appends new interaction to episodic history and updates long-term interaction count.
    """
    domain = "enterprise-client.org"
    session_1_task = "task-session-1-100"
    session_2_task = "task-session-2-200"

    # --- SESSION 1 ---
    # 1. Ephemeral working state during execution
    working_state_s1 = WorkingMemoryState(
        task_id=session_1_task,
        current_node="draft_response",
        state_snapshot={"lead_score": 88.0, "requires_hitl": True},
    )
    await memory_service.set_working_state(working_state_s1)
    assert (await memory_service.get_working_state(session_1_task)) is not None

    # 2. Complete session 1: commit episodic record & update long-term dossier
    await memory_service.update_episodic(
        task_id=session_1_task,
        account_domain=domain,
        inquiry_summary="Initial inquiry regarding enterprise Okta SSO and SLA.",
        actions_taken=[
            {"node": "lead_qualification", "tier": "TIER_1_ENTERPRISE"},
            {"node": "hitl_gate", "status": "APPROVED"},
        ],
        human_edits_applied={"modified_subject": True, "reviewer": "operator-1"},
        outcome="COMPLETED",
        sentiment="POSITIVE",
    )

    await memory_service.update_long_term(
        domain=domain,
        company_name="Enterprise Client Inc",
        tier="TIER_1_ENTERPRISE",
        interaction_note="Inquiry successfully answered. Approved custom SLA terms.",
        agreed_constraints={"custom_discount": "0%", "sla": "99.99%"},
        preferred_tech_stack=["Okta", "AWS"],
    )

    # 3. Clean up ephemeral working state for session 1
    await memory_service.delete_working_state(session_1_task)
    assert (await memory_service.get_working_state(session_1_task)) is None

    # --- SESSION 2 ---
    # 1. Verify working state isolation: session 1 state does not leak into session 2
    assert (await memory_service.get_working_state(session_2_task)) is None

    # 2. Recall memory for session 2: long-term dossier and episodic records persist
    context = await memory_service.recall(
        query="Okta SSO pricing renewal",
        account_domain=domain,
    )

    dossier = context["account_dossier"]
    assert dossier is not None
    assert dossier.domain == domain
    assert dossier.interaction_count == 1
    assert dossier.agreed_constraints["sla"] == "99.99%"
    assert "Okta" in dossier.preferred_tech_stack

    episodes = context["episodic_records"]
    assert len(episodes) == 1
    assert episodes[0].task_id == session_1_task
    assert episodes[0].human_edits_applied == {
        "modified_subject": True,
        "reviewer": "operator-1",
    }

    # 3. Session 2 updates episodic and long-term memory
    await memory_service.update_episodic(
        task_id=session_2_task,
        account_domain=domain,
        inquiry_summary="Follow-up question on invoice schedule.",
        outcome="COMPLETED",
    )

    updated_dossier = await memory_service.update_long_term(
        domain=domain,
        interaction_note="Invoice schedule confirmed.",
        agreed_constraints={"payment_terms": "Net 30"},
    )

    assert updated_dossier.interaction_count == 2
    assert updated_dossier.agreed_constraints["sla"] == "99.99%"
    assert updated_dossier.agreed_constraints["payment_terms"] == "Net 30"
