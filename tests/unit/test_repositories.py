"""Unit tests for the repository layer across all domain entities.

Tests cover:
1. AccountRepository and ContactRepository CRUD, domain lookups, and primary contact queries.
2. WorkflowSessionRepository and InboundInquiryRepository task status updates and filters.
3. HitlApprovalQueueRepository pending listing, resolution, and Decimal deal values.
4. ExecutionAuditLogRepository append-only invariant, trace_id lookups, and exclusion of update/delete.
5. KnowledgeDocumentRepository and KnowledgeChunkRepository hash lookup and section citations.
"""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.account import Account, Contact
from backend.app.models.approval import HitlApprovalQueue
from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from backend.app.models.workflow import InboundInquiry, WorkflowSession
from backend.app.repositories.account import AccountRepository, ContactRepository
from backend.app.repositories.approval import HitlApprovalQueueRepository
from backend.app.repositories.audit import ExecutionAuditLogRepository
from backend.app.repositories.knowledge import (
    KnowledgeChunkRepository,
    KnowledgeDocumentRepository,
)
from backend.app.repositories.workflow import (
    InboundInquiryRepository,
    WorkflowSessionRepository,
)


@pytest.mark.asyncio
async def test_account_and_contact_repositories(sqlite_session: AsyncSession):
    """Test AccountRepository and ContactRepository async CRUD operations."""
    account_repo = AccountRepository(sqlite_session)
    contact_repo = ContactRepository(sqlite_session)

    # 1. Create Account
    account = Account(
        domain="cloudtech.io",
        company_name="CloudTech Inc",
        industry="Cloud Services",
        headcount_range="1001-5000",
        headquarters="Austin, TX",
        tier="TIER_1_ENTERPRISE",
        account_dossier={"funding": "Series C"},
    )
    created_account = await account_repo.create(account)
    assert created_account.id is not None
    assert created_account.domain == "cloudtech.io"

    # 2. Lookup by domain
    by_domain = await account_repo.get_by_domain("cloudtech.io")
    assert by_domain is not None
    assert by_domain.company_name == "CloudTech Inc"

    # 3. Create Contacts
    primary_contact = Contact(
        account_id=created_account.id,
        email="cto@cloudtech.io",
        name="Sarah Jenkins",
        role="Chief Technology Officer",
        is_primary=True,
    )
    secondary_contact = Contact(
        account_id=created_account.id,
        email="dev@cloudtech.io",
        name="Bob Builder",
        role="Lead Architect",
        is_primary=False,
    )
    await contact_repo.create(primary_contact)
    await contact_repo.create(secondary_contact)

    # 4. Lookup contact by email
    by_email = await contact_repo.get_by_email("cto@cloudtech.io")
    assert by_email is not None
    assert by_email.is_primary is True

    # 5. List contacts by account
    contacts = await contact_repo.list_by_account(created_account.id)
    assert len(contacts) == 2
    assert contacts[0].is_primary is True

    # 6. Lookup primary contact
    primary = await contact_repo.get_primary_for_account(created_account.id)
    assert primary is not None
    assert primary.name == "Sarah Jenkins"

    # 7. Eager load account with contacts
    acc_with_contacts = await account_repo.get_with_contacts(created_account.id)
    assert acc_with_contacts is not None
    assert len(acc_with_contacts.contacts) == 2

    # 8. List by tier
    tier1_accounts = await account_repo.list_by_tier("TIER_1_ENTERPRISE")
    assert len(tier1_accounts) >= 1

    # 9. Count and delete
    count = await account_repo.count(domain="cloudtech.io")
    assert count == 1
    deleted = await contact_repo.delete(secondary_contact.id)
    assert deleted is True


@pytest.mark.asyncio
async def test_workflow_session_and_inquiry_repositories(sqlite_session: AsyncSession):
    """Test WorkflowSessionRepository and InboundInquiryRepository lifecycle operations."""
    session_repo = WorkflowSessionRepository(sqlite_session)
    inquiry_repo = InboundInquiryRepository(sqlite_session)

    task_id = f"task-repo-{uuid.uuid4().hex[:8]}"

    # 1. Create WorkflowSession
    session_obj = WorkflowSession(
        task_id=task_id,
        status="running",
        current_node="intake_classify",
        state_snapshot={"stage": "intake"},
    )
    await session_repo.create(session_obj)

    # 2. Get by task_id
    fetched_session = await session_repo.get_by_task_id(task_id)
    assert fetched_session is not None
    assert fetched_session.status == "running"

    # 3. Update status and node
    updated_session = await session_repo.update_status(
        task_id=task_id,
        status="paused_hitl",
        current_node="hitl_wait",
        checkpoint_id="chk-001",
        state_snapshot={"stage": "hitl"},
    )
    assert updated_session is not None
    assert updated_session.status == "paused_hitl"
    assert updated_session.checkpoint_id == "chk-001"

    # 4. Create InboundInquiry
    inquiry = InboundInquiry(
        task_id=task_id,
        workflow_session_id=session_obj.id,
        sender_email="prospect@enterprise.com",
        sender_name="Jane Doe",
        body_plain="Inquiry about platform availability.",
        intent="NEW_SALES_LEAD",
        status="PROCESSING",
    )
    await inquiry_repo.create(inquiry)

    # 5. Get inquiry by task_id and list by status
    fetched_inquiry = await inquiry_repo.get_by_task_id(task_id)
    assert fetched_inquiry is not None
    assert fetched_inquiry.sender_email == "prospect@enterprise.com"

    processing_inquiries = await inquiry_repo.list_by_status("PROCESSING")
    assert len(processing_inquiries) >= 1


@pytest.mark.asyncio
async def test_hitl_approval_queue_repository(sqlite_session: AsyncSession):
    """Test HitlApprovalQueueRepository resolution and Decimal monetary precision."""
    queue_repo = HitlApprovalQueueRepository(sqlite_session)

    task_id = f"task-hitl-{uuid.uuid4().hex[:8]}"
    deal_amount = Decimal("35000.00")

    item = HitlApprovalQueue(
        task_id=task_id,
        deal_value_estimate=deal_amount,
        trigger_reasons=["DEAL_SIZE_EXCEEDS_25K"],
        proposed_draft_subject="Proposal for Enterprise Plan",
        proposed_draft_body="Draft response body...",
        status="PENDING",
    )
    await queue_repo.create(item)

    # 1. Fetch by task_id
    fetched = await queue_repo.get_by_task_id(task_id)
    assert fetched is not None
    assert fetched.deal_value_estimate == Decimal("35000.00")
    assert isinstance(fetched.deal_value_estimate, Decimal)

    # 2. List pending
    pending_items = await queue_repo.list_pending()
    assert any(i.task_id == task_id for i in pending_items)

    # 3. Resolve approval item
    resolved = await queue_repo.resolve(
        task_id=task_id,
        status="APPROVED",
        assigned_operator_id="operator@techopscorp.com",
        operator_notes="Approved with standard tier discount.",
    )
    assert resolved is not None
    assert resolved.status == "APPROVED"
    assert resolved.assigned_operator_id == "operator@techopscorp.com"
    assert resolved.reviewed_at is not None


@pytest.mark.asyncio
async def test_execution_audit_log_repository_append_only(sqlite_session: AsyncSession):
    """Verify ExecutionAuditLogRepository enforces append-only semantics."""
    audit_repo = ExecutionAuditLogRepository(sqlite_session)

    # Invariant: No update or delete methods permitted on audit repository
    assert not hasattr(audit_repo, "update")
    assert not hasattr(audit_repo, "delete")

    task_id = f"task-audit-{uuid.uuid4().hex[:8]}"
    trace_id = "trace-rep-42"

    # Append entry 1
    entry1 = await audit_repo.append(
        task_id=task_id,
        node_name="intake_classify",
        agent_name="IntakeAgent",
        tool_called=None,
        input_payload={"email_length": 150},
        output_payload={"intent": "NEW_SALES_LEAD"},
        execution_time_ms=120,
        trace_id=trace_id,
    )
    assert entry1.id is not None
    assert entry1.task_id == task_id

    # Append entry 2
    entry2 = await audit_repo.append(
        task_id=task_id,
        node_name="research_enrichment",
        agent_name="ResearchAgent",
        tool_called="tavily_search",
        input_payload={"domain": "enterprise.com"},
        output_payload={"employees": 800},
        execution_time_ms=340,
        trace_id=trace_id,
    )
    assert entry2.id > entry1.id

    # List by task_id
    task_logs = await audit_repo.list_by_task_id(task_id)
    assert len(task_logs) == 2
    assert task_logs[0].node_name == "intake_classify"
    assert task_logs[1].node_name == "research_enrichment"

    # List by trace_id
    trace_logs = await audit_repo.list_by_trace_id(trace_id)
    assert len(trace_logs) >= 2

    # Count
    total = await audit_repo.count(task_id=task_id)
    assert total == 2


@pytest.mark.asyncio
async def test_knowledge_repositories(sqlite_session: AsyncSession):
    """Test KnowledgeDocumentRepository and KnowledgeChunkRepository operations."""
    doc_repo = KnowledgeDocumentRepository(sqlite_session)
    chunk_repo = KnowledgeChunkRepository(sqlite_session)

    file_hash = "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789"
    doc = KnowledgeDocument(
        title="Enterprise Rate Card 2026",
        file_path="pricing/enterprise_rate_card.md",
        file_type="md",
        file_hash=file_hash,
        total_chunks=1,
        metadata_json={"tier": 3},
    )
    created_doc = await doc_repo.create(doc)

    # Lookup by hash
    by_hash = await doc_repo.get_by_hash(file_hash)
    assert by_hash is not None
    assert by_hash.title == "Enterprise Rate Card 2026"

    # Create chunk
    chunk = KnowledgeChunk(
        document_id=created_doc.id,
        document_title=created_doc.title,
        section_name="pricing:enterprise_rate_card:tier_3",
        content="Tier 3 Enterprise: custom quote, dedicated AE, starting at $25,000/yr.",
        chunk_index=0,
        embedding=[0.1, 0.2, 0.3],
    )
    await chunk_repo.create(chunk)

    # List by document
    chunks = await chunk_repo.list_by_document(created_doc.id)
    assert len(chunks) == 1
    assert chunks[0].section_name == "pricing:enterprise_rate_card:tier_3"

    # Search by section
    section_chunks = await chunk_repo.list_by_section(
        "pricing:enterprise_rate_card:tier_3"
    )
    assert len(section_chunks) >= 1

    # Fetch document with eager chunks
    doc_with_chunks = await doc_repo.get_with_chunks(created_doc.id)
    assert doc_with_chunks is not None
    assert len(doc_with_chunks.chunks) == 1
