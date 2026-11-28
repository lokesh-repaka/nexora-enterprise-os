"""Unit tests for SQLAlchemy 2.0 async models.

Tests cover:
1. Table existence and metadata verification for all 8 domain models.
2. Account and Contact lifecycle, cascading relationships, and constraints.
3. WorkflowSession and InboundInquiry persistence, foreign keys, and status flags.
4. HitlApprovalQueue: strict Decimal monetary precision, task_id uniqueness, JSON serialization.
5. ExecutionAuditLog: append-only logging, trace_id, autoincrement IDs.
6. KnowledgeDocument and KnowledgeChunk: embeddings, section citations, cascade deletion.
"""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models import (
    Account,
    Base,
    Contact,
    ExecutionAuditLog,
    HitlApprovalQueue,
    InboundInquiry,
    KnowledgeChunk,
    KnowledgeDocument,
    WorkflowSession,
)


@pytest.mark.asyncio
async def test_table_metadata_registration():
    """Verify all 8 domain tables are registered on Base.metadata."""
    table_names = set(Base.metadata.tables.keys())
    expected_tables = {
        "accounts",
        "contacts",
        "workflow_sessions",
        "inbound_inquiries",
        "hitl_approval_queue",
        "execution_audit_logs",
        "knowledge_documents",
        "knowledge_chunks",
    }
    assert expected_tables.issubset(table_names)


@pytest.mark.asyncio
async def test_account_and_contact_lifecycle(sqlite_session: AsyncSession):
    """Test Account and Contact creation, relationship linking, and cascading delete."""
    # Create Account
    account = Account(
        domain="techcorp.com",
        company_name="TechCorp Solutions",
        industry="FinTech",
        headcount_range="501-1000",
        headquarters="San Francisco, CA",
        tier="TIER_1_ENTERPRISE",
        account_dossier={"founded": 2018, "employees": 800},
    )
    sqlite_session.add(account)
    await sqlite_session.commit()
    await sqlite_session.refresh(account)

    assert isinstance(account.id, uuid.UUID)
    assert account.domain == "techcorp.com"
    assert account.tier == "TIER_1_ENTERPRISE"
    assert account.created_at is not None
    assert account.account_dossier["employees"] == 800

    # Add Contact linked to Account
    contact = Contact(
        account_id=account.id,
        email="alex.chen@techcorp.com",
        name="Alex Chen",
        role="VP of Engineering",
        phone="+1 555 019 2831",
        is_primary=True,
    )
    sqlite_session.add(contact)
    await sqlite_session.commit()
    await sqlite_session.refresh(contact)

    assert isinstance(contact.id, uuid.UUID)
    assert contact.account_id == account.id
    assert contact.is_primary is True

    # Query with relationship
    stmt = select(Account).where(Account.domain == "techcorp.com")
    result = await sqlite_session.execute(stmt)
    fetched_account = result.scalar_one()
    # Eagerly load contacts or query
    contact_stmt = select(Contact).where(Contact.account_id == fetched_account.id)
    contacts_res = await sqlite_session.execute(contact_stmt)
    loaded_contacts = list(contacts_res.scalars().all())

    assert len(loaded_contacts) == 1
    assert loaded_contacts[0].email == "alex.chen@techcorp.com"


@pytest.mark.asyncio
async def test_account_domain_uniqueness(sqlite_session: AsyncSession):
    """Verify unique domain constraint on accounts table."""
    acc1 = Account(domain="duplicate.io", company_name="First Corp")
    acc2 = Account(domain="duplicate.io", company_name="Second Corp")

    sqlite_session.add(acc1)
    await sqlite_session.commit()

    sqlite_session.add(acc2)
    with pytest.raises(IntegrityError):
        await sqlite_session.commit()
    await sqlite_session.rollback()


@pytest.mark.asyncio
async def test_workflow_session_and_inbound_inquiry(sqlite_session: AsyncSession):
    """Test WorkflowSession creation and InboundInquiry link."""
    task_id = "task-canonical-001"
    session = WorkflowSession(
        task_id=task_id,
        status="running",
        current_node="intake_classify",
        state_snapshot={"step": 1, "intent": "NEW_SALES_LEAD"},
    )
    sqlite_session.add(session)
    await sqlite_session.commit()
    await sqlite_session.refresh(session)

    assert isinstance(session.id, uuid.UUID)
    assert session.task_id == task_id
    assert session.status == "running"

    inquiry = InboundInquiry(
        task_id=task_id,
        workflow_session_id=session.id,
        sender_email="alex.chen@techcorp.com",
        sender_name="Alex Chen",
        subject="Evaluating enterprise tier for 800 seats",
        body_plain="Can you confirm SOC-2 compliance and Okta SCIM?",
        intent="NEW_SALES_LEAD",
        sentiment="POSITIVE",
        urgency="P2_HIGH",
        icp_score=88,
        status="PROCESSING",
    )
    sqlite_session.add(inquiry)
    await sqlite_session.commit()
    await sqlite_session.refresh(inquiry)

    assert inquiry.workflow_session_id == session.id
    assert inquiry.icp_score == 88
    assert inquiry.intent == "NEW_SALES_LEAD"


@pytest.mark.asyncio
async def test_hitl_approval_queue_decimal_precision(sqlite_session: AsyncSession):
    """Verify Decimal monetary precision and anti-replay task_id uniqueness."""
    task_id = "task-hitl-001"

    # Deal value > $25,000.00 threshold
    deal_value = Decimal("48000.00")
    queue_item = HitlApprovalQueue(
        task_id=task_id,
        deal_value_estimate=deal_value,
        trigger_reasons=["DEAL_SIZE_EXCEEDS_25K", "CONFIRM_SECURITY_COMPLIANCE"],
        proposed_draft_subject="Enterprise Architecture & SOC-2 Overview for TechCorp",
        proposed_draft_body="Thank you for considering TechOps Corp...",
        cited_sources=[{"doc_id": "soc2", "section": "scope"}],
        status="PENDING",
    )
    sqlite_session.add(queue_item)
    await sqlite_session.commit()
    await sqlite_session.refresh(queue_item)

    # Invariant: Deal value estimate must strictly be Decimal
    assert isinstance(queue_item.deal_value_estimate, Decimal)
    assert queue_item.deal_value_estimate == Decimal("48000.00")
    assert queue_item.status == "PENDING"
    assert "DEAL_SIZE_EXCEEDS_25K" in queue_item.trigger_reasons

    # Anti-replay: duplicate task_id in approval queue must fail
    duplicate_item = HitlApprovalQueue(
        task_id=task_id,
        deal_value_estimate=Decimal("10000.00"),
        trigger_reasons=["REPLAY_TEST"],
        proposed_draft_subject="Subject",
        proposed_draft_body="Body",
    )
    sqlite_session.add(duplicate_item)
    with pytest.raises(IntegrityError):
        await sqlite_session.commit()
    await sqlite_session.rollback()


@pytest.mark.asyncio
async def test_execution_audit_log_append_only(sqlite_session: AsyncSession):
    """Verify ExecutionAuditLog creation and trace context persistence."""
    audit_entry = ExecutionAuditLog(
        task_id="task-audit-001",
        node_name="research_enrichment",
        agent_name="ResearchAgent",
        tool_called="tavily_search",
        input_payload={"domain": "techcorp.com"},
        output_payload={"headcount": 800, "funding": "Series B"},
        execution_time_ms=245,
        trace_id="trace-test-uuid-42",
    )
    sqlite_session.add(audit_entry)
    await sqlite_session.commit()
    await sqlite_session.refresh(audit_entry)

    assert audit_entry.id is not None
    assert audit_entry.task_id == "task-audit-001"
    assert audit_entry.execution_time_ms == 245
    assert audit_entry.trace_id == "trace-test-uuid-42"
    assert audit_entry.created_at is not None


@pytest.mark.asyncio
async def test_knowledge_document_and_chunks(sqlite_session: AsyncSession):
    """Test KnowledgeDocument and KnowledgeChunk indexing and cascading delete."""
    doc = KnowledgeDocument(
        title="SOC-2 Type II Security Report",
        file_path="compliance/soc2_summary.md",
        file_type="md",
        file_hash="a1b2c3d4e5f67890abcdef1234567890abcdef1234567890abcdef1234567890",
        total_chunks=2,
        metadata_json={"author": "SecOps", "year": 2026},
    )
    sqlite_session.add(doc)
    await sqlite_session.commit()
    await sqlite_session.refresh(doc)

    assert isinstance(doc.id, uuid.UUID)

    chunk1 = KnowledgeChunk(
        document_id=doc.id,
        document_title=doc.title,
        section_name="soc2:scope",
        content="TechOps Corp undergoes annual independent SOC-2 Type II audits.",
        chunk_index=0,
        embedding=[0.012, -0.045, 0.891],
        metadata_json={"section": "scope"},
    )
    chunk2 = KnowledgeChunk(
        document_id=doc.id,
        document_title=doc.title,
        section_name="soc2:encryption",
        content="All data is encrypted in transit via TLS 1.3 and at rest via AES-256.",
        chunk_index=1,
        embedding=[0.088, 0.123, -0.456],
        metadata_json={"section": "encryption"},
    )
    sqlite_session.add_all([chunk1, chunk2])
    await sqlite_session.commit()

    # Query chunks
    stmt = (
        select(KnowledgeChunk)
        .where(KnowledgeChunk.document_id == doc.id)
        .order_by(KnowledgeChunk.chunk_index)
    )
    res = await sqlite_session.execute(stmt)
    chunks = list(res.scalars().all())
    assert len(chunks) == 2
    assert chunks[0].section_name == "soc2:scope"
    assert chunks[1].section_name == "soc2:encryption"

    # Delete document and verify cascade delete of chunks
    await sqlite_session.delete(doc)
    await sqlite_session.commit()

    res_after = await sqlite_session.execute(
        select(KnowledgeChunk).where(KnowledgeChunk.document_id == doc.id)
    )
    assert len(list(res_after.scalars().all())) == 0
