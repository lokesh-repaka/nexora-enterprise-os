"""Initial database schema migration for TechOps Corp platform.

Revision ID: 001_initial_schema
Revises: None
Create Date: 2026-11-28 21:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision: str = "001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(JSONB, "postgresql")


def upgrade() -> None:
    # 1. Accounts Table
    op.create_table(
        "accounts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("domain", sa.String(255), unique=True, nullable=False),
        sa.Column("company_name", sa.String(255), nullable=False),
        sa.Column("industry", sa.String(100), nullable=True),
        sa.Column("headcount_range", sa.String(50), nullable=True),
        sa.Column("headquarters", sa.String(100), nullable=True),
        sa.Column(
            "tier", sa.String(50), server_default="TIER_3_SELFSERVE", nullable=False
        ),
        sa.Column("assigned_ae_id", sa.String(100), nullable=True),
        sa.Column("account_dossier", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_accounts_domain", "accounts", ["domain"])

    # 2. Contacts Table
    op.create_table(
        "contacts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "account_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("role", sa.String(100), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column(
            "is_primary", sa.Boolean(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_contacts_account_id", "contacts", ["account_id"])
    op.create_index("idx_contacts_email", "contacts", ["email"])

    # 3. Workflow Sessions Table
    op.create_table(
        "workflow_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("task_id", sa.String(100), unique=True, nullable=False),
        sa.Column("status", sa.String(50), server_default="running", nullable=False),
        sa.Column("current_node", sa.String(100), nullable=True),
        sa.Column("checkpoint_id", sa.String(100), nullable=True),
        sa.Column("state_snapshot", JSON_TYPE, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_workflow_sessions_task_id", "workflow_sessions", ["task_id"])
    op.create_index("idx_workflow_sessions_status", "workflow_sessions", ["status"])

    # 4. Inbound Inquiries Table
    op.create_table(
        "inbound_inquiries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("task_id", sa.String(100), unique=True, nullable=False),
        sa.Column(
            "workflow_session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("workflow_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "account_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("accounts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("sender_email", sa.String(255), nullable=False),
        sa.Column("sender_name", sa.String(255), nullable=True),
        sa.Column("subject", sa.Text(), nullable=True),
        sa.Column("body_plain", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(50), nullable=True),
        sa.Column("sentiment", sa.String(50), nullable=True),
        sa.Column("urgency", sa.String(50), nullable=True),
        sa.Column("icp_score", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(50), server_default="PROCESSING", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_inquiries_task_id", "inbound_inquiries", ["task_id"])
    op.create_index("idx_inquiries_status", "inbound_inquiries", ["status"])
    op.create_index("idx_inquiries_account_id", "inbound_inquiries", ["account_id"])
    op.create_index("idx_inquiries_sender_email", "inbound_inquiries", ["sender_email"])

    # 5. HITL Approval Queue Table
    op.create_table(
        "hitl_approval_queue",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("task_id", sa.String(100), unique=True, nullable=False),
        sa.Column(
            "workflow_session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("workflow_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "inquiry_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("inbound_inquiries.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "deal_value_estimate",
            sa.Numeric(12, 2, asdecimal=True),
            server_default="0.00",
            nullable=False,
        ),
        sa.Column("trigger_reasons", JSON_TYPE, nullable=False),
        sa.Column("proposed_draft_subject", sa.Text(), nullable=False),
        sa.Column("proposed_draft_body", sa.Text(), nullable=False),
        sa.Column("cited_sources", JSON_TYPE, nullable=False),
        sa.Column("status", sa.String(50), server_default="PENDING", nullable=False),
        sa.Column("assigned_operator_id", sa.String(100), nullable=True),
        sa.Column("operator_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_hitl_task_id", "hitl_approval_queue", ["task_id"])
    op.create_index("idx_hitl_status", "hitl_approval_queue", ["status"])

    # 6. Execution Audit Logs Table
    op.create_table(
        "execution_audit_logs",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer, "sqlite"),
            primary_key=True,
            autoincrement=True,
        ),
        sa.Column("task_id", sa.String(100), nullable=False),
        sa.Column(
            "workflow_session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("workflow_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("node_name", sa.String(100), nullable=False),
        sa.Column("agent_name", sa.String(100), nullable=False),
        sa.Column("tool_called", sa.String(100), nullable=True),
        sa.Column("input_payload", JSON_TYPE, nullable=True),
        sa.Column("output_payload", JSON_TYPE, nullable=True),
        sa.Column("execution_time_ms", sa.Integer(), nullable=True),
        sa.Column("trace_id", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_audit_task_id", "execution_audit_logs", ["task_id"])
    op.create_index("idx_audit_trace_id", "execution_audit_logs", ["trace_id"])

    # 7. Knowledge Documents Table
    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("file_type", sa.String(50), nullable=False),
        sa.Column("file_hash", sa.String(64), nullable=False),
        sa.Column("total_chunks", sa.Integer(), server_default="0", nullable=False),
        sa.Column("metadata_json", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_knowledge_docs_hash", "knowledge_documents", ["file_hash"])

    # 8. Knowledge Chunks Table
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("document_title", sa.String(255), nullable=False),
        sa.Column("section_name", sa.String(255), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("embedding", JSON_TYPE, nullable=True),
        sa.Column("metadata_json", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_knowledge_chunks_doc_id", "knowledge_chunks", ["document_id"])
    op.create_index(
        "idx_knowledge_chunks_section", "knowledge_chunks", ["section_name"]
    )


def downgrade() -> None:
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_documents")
    op.drop_table("execution_audit_logs")
    op.drop_table("hitl_approval_queue")
    op.drop_table("inbound_inquiries")
    op.drop_table("workflow_sessions")
    op.drop_table("contacts")
    op.drop_table("accounts")
