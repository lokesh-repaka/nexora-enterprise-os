-- ==============================================================================
-- TechOps Corp — Enterprise Autonomous Operations & Agentic DevOps Platform
-- Canonical Database Schema (PostgreSQL 16 with pgvector & UUID support)
-- ==============================================================================

-- 1. Enable Required Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgvector";

-- 2. Accounts Table (Long-Term Relationship Memory)
CREATE TABLE IF NOT EXISTS accounts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    domain VARCHAR(255) UNIQUE NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    industry VARCHAR(100),
    headcount_range VARCHAR(50),
    headquarters VARCHAR(100),
    tier VARCHAR(50) DEFAULT 'TIER_3_SELFSERVE' NOT NULL,
    assigned_ae_id VARCHAR(100),
    account_dossier JSONB DEFAULT '{}'::jsonb NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_accounts_domain ON accounts(domain);
CREATE INDEX IF NOT EXISTS idx_accounts_tier ON accounts(tier);

-- 3. Contacts Table (Enterprise Stakeholders)
CREATE TABLE IF NOT EXISTS contacts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    account_id UUID REFERENCES accounts(id) ON DELETE CASCADE,
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    role VARCHAR(100),
    phone VARCHAR(50),
    is_primary BOOLEAN DEFAULT FALSE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contacts_account_id ON contacts(account_id);
CREATE INDEX IF NOT EXISTS idx_contacts_email ON contacts(email);

-- 4. Workflow Sessions Table (State & Trace Progress)
CREATE TABLE IF NOT EXISTS workflow_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id VARCHAR(100) UNIQUE NOT NULL,
    status VARCHAR(50) DEFAULT 'running' NOT NULL,
    current_node VARCHAR(100),
    checkpoint_id VARCHAR(100),
    state_snapshot JSONB DEFAULT '{}'::jsonb NOT NULL,
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_workflow_sessions_task_id ON workflow_sessions(task_id);
CREATE INDEX IF NOT EXISTS idx_workflow_sessions_status ON workflow_sessions(status);

-- 5. Inbound Inquiries Table (Raw Inbound Events & Triage)
CREATE TABLE IF NOT EXISTS inbound_inquiries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id VARCHAR(100) UNIQUE NOT NULL,
    workflow_session_id UUID REFERENCES workflow_sessions(id) ON DELETE SET NULL,
    account_id UUID REFERENCES accounts(id) ON DELETE SET NULL,
    sender_email VARCHAR(255) NOT NULL,
    sender_name VARCHAR(255),
    subject TEXT,
    body_plain TEXT NOT NULL,
    intent VARCHAR(50),
    sentiment VARCHAR(50),
    urgency VARCHAR(50),
    icp_score INT,
    status VARCHAR(50) DEFAULT 'PROCESSING' NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inquiries_task_id ON inbound_inquiries(task_id);
CREATE INDEX IF NOT EXISTS idx_inquiries_status ON inbound_inquiries(status);
CREATE INDEX IF NOT EXISTS idx_inquiries_account_id ON inbound_inquiries(account_id);
CREATE INDEX IF NOT EXISTS idx_inquiries_sender_email ON inbound_inquiries(sender_email);

-- 6. Human-in-the-Loop (HITL) Approval Queue Table
-- Invariants: deal_value_estimate uses NUMERIC(12,2); task_id is UNIQUE (anti-replay)
CREATE TABLE IF NOT EXISTS hitl_approval_queue (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id VARCHAR(100) UNIQUE NOT NULL,
    workflow_session_id UUID REFERENCES workflow_sessions(id) ON DELETE SET NULL,
    inquiry_id UUID REFERENCES inbound_inquiries(id) ON DELETE SET NULL,
    deal_value_estimate NUMERIC(12, 2) DEFAULT 0.00 NOT NULL,
    trigger_reasons JSONB DEFAULT '[]'::jsonb NOT NULL,
    proposed_draft_subject TEXT NOT NULL,
    proposed_draft_body TEXT NOT NULL,
    cited_sources JSONB DEFAULT '[]'::jsonb NOT NULL,
    status VARCHAR(50) DEFAULT 'PENDING' NOT NULL,
    assigned_operator_id VARCHAR(100),
    operator_notes TEXT,
    reviewed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_hitl_task_id ON hitl_approval_queue(task_id);
CREATE INDEX IF NOT EXISTS idx_hitl_status ON hitl_approval_queue(status);

-- 7. Execution Audit Logs Table
-- Invariant: Strictly append-only (No UPDATE or DELETE allowed)
CREATE TABLE IF NOT EXISTS execution_audit_logs (
    id BIGSERIAL PRIMARY KEY,
    task_id VARCHAR(100) NOT NULL,
    workflow_session_id UUID REFERENCES workflow_sessions(id) ON DELETE SET NULL,
    node_name VARCHAR(100) NOT NULL,
    agent_name VARCHAR(100) NOT NULL,
    tool_called VARCHAR(100),
    input_payload JSONB,
    output_payload JSONB,
    execution_time_ms INT,
    trace_id VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_task_id ON execution_audit_logs(task_id);
CREATE INDEX IF NOT EXISTS idx_audit_trace_id ON execution_audit_logs(trace_id);
CREATE INDEX IF NOT EXISTS idx_audit_created_at ON execution_audit_logs(created_at);

-- 8. Knowledge Documents Table (Internal Collateral & Rate Cards)
CREATE TABLE IF NOT EXISTS knowledge_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    file_hash VARCHAR(64) NOT NULL,
    total_chunks INT DEFAULT 0 NOT NULL,
    metadata_json JSONB DEFAULT '{}'::jsonb NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_knowledge_docs_hash ON knowledge_documents(file_hash);

-- 9. Knowledge Chunks Table (Agentic RAG Vectors & Section Citations)
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_id UUID REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    document_title VARCHAR(255) NOT NULL,
    section_name VARCHAR(255),
    content TEXT NOT NULL,
    chunk_index INT DEFAULT 0 NOT NULL,
    embedding vector(1536),
    metadata_json JSONB DEFAULT '{}'::jsonb NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_doc_id ON knowledge_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_section ON knowledge_chunks(section_name);
-- Cosine distance index for pgvector
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding 
    ON knowledge_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
