-- ==============================================================================
-- TechOps Corp — Supabase / PostgreSQL Row-Level Security (RLS) Policies
-- Enforces RBAC roles: 'admin', 'operator', 'sdr', 'viewer'
-- Invariant: execution_audit_logs is strictly append-only (No UPDATE or DELETE).
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. Helper Function: Extract User Role from JWT
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION auth_role() 
RETURNS TEXT AS $$
BEGIN
    -- Compatible with Supabase auth.jwt() and custom request.jwt.claims
    RETURN COALESCE(
        current_setting('request.jwt.claims', true)::jsonb ->> 'role',
        (NULLIF(current_setting('request.jwt.claim.role', true), ''))
    );
END;
$$ LANGUAGE plpgsql STABLE;

-- ------------------------------------------------------------------------------
-- 2. Enable Row-Level Security on All Tables
-- ------------------------------------------------------------------------------
ALTER TABLE accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE inbound_inquiries ENABLE ROW LEVEL SECURITY;
ALTER TABLE hitl_approval_queue ENABLE ROW LEVEL SECURITY;
ALTER TABLE execution_audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_chunks ENABLE ROW LEVEL SECURITY;

-- ------------------------------------------------------------------------------
-- 3. Accounts Table Policies
-- viewer, sdr, operator: SELECT
-- admin: ALL
-- operator/sdr: NO DELETE
-- ------------------------------------------------------------------------------
CREATE POLICY accounts_select_policy ON accounts
    FOR SELECT USING (auth_role() IN ('viewer', 'sdr', 'operator', 'admin'));

CREATE POLICY accounts_admin_all_policy ON accounts
    FOR ALL USING (auth_role() = 'admin');

CREATE POLICY accounts_operator_insert_update_policy ON accounts
    FOR INSERT WITH CHECK (auth_role() IN ('operator', 'admin'));

CREATE POLICY accounts_operator_update_policy ON accounts
    FOR UPDATE USING (auth_role() IN ('operator', 'admin'));

-- ------------------------------------------------------------------------------
-- 4. Contacts Table Policies
-- viewer, sdr, operator, admin: SELECT
-- admin: ALL (including delete)
-- operator/sdr: INSERT, UPDATE (no delete)
-- ------------------------------------------------------------------------------
CREATE POLICY contacts_select_policy ON contacts
    FOR SELECT USING (auth_role() IN ('viewer', 'sdr', 'operator', 'admin'));

CREATE POLICY contacts_admin_all_policy ON contacts
    FOR ALL USING (auth_role() = 'admin');

CREATE POLICY contacts_modify_policy ON contacts
    FOR INSERT WITH CHECK (auth_role() IN ('sdr', 'operator', 'admin'));

CREATE POLICY contacts_update_policy ON contacts
    FOR UPDATE USING (auth_role() IN ('sdr', 'operator', 'admin'));

-- ------------------------------------------------------------------------------
-- 5. Workflow Sessions & Inquiries Policies
-- All roles: SELECT
-- operator & admin: INSERT, UPDATE
-- ------------------------------------------------------------------------------
CREATE POLICY workflow_sessions_select_policy ON workflow_sessions
    FOR SELECT USING (auth_role() IN ('viewer', 'sdr', 'operator', 'admin'));

CREATE POLICY workflow_sessions_modify_policy ON workflow_sessions
    FOR ALL USING (auth_role() IN ('operator', 'admin'));

CREATE POLICY inquiries_select_policy ON inbound_inquiries
    FOR SELECT USING (auth_role() IN ('viewer', 'sdr', 'operator', 'admin'));

CREATE POLICY inquiries_modify_policy ON inbound_inquiries
    FOR ALL USING (auth_role() IN ('operator', 'admin'));

-- ------------------------------------------------------------------------------
-- 6. HITL Approval Queue Policies
-- viewer, sdr: SELECT
-- operator: SELECT, UPDATE (approve/reject/modify)
-- admin: ALL
-- sdr: CANNOT approve deals above tier (enforced at API & RLS)
-- ------------------------------------------------------------------------------
CREATE POLICY hitl_select_policy ON hitl_approval_queue
    FOR SELECT USING (auth_role() IN ('viewer', 'sdr', 'operator', 'admin'));

CREATE POLICY hitl_operator_update_policy ON hitl_approval_queue
    FOR UPDATE USING (auth_role() IN ('operator', 'admin'));

CREATE POLICY hitl_admin_all_policy ON hitl_approval_queue
    FOR ALL USING (auth_role() = 'admin');

-- ------------------------------------------------------------------------------
-- 7. Execution Audit Logs Policies
-- INVARIANT: Strictly append-only. Zero UPDATE or DELETE for ANY role.
-- ------------------------------------------------------------------------------
CREATE POLICY audit_logs_select_policy ON execution_audit_logs
    FOR SELECT USING (auth_role() IN ('viewer', 'sdr', 'operator', 'admin'));

CREATE POLICY audit_logs_insert_policy ON execution_audit_logs
    FOR INSERT WITH CHECK (auth_role() IN ('operator', 'admin'));

-- Note: No UPDATE or DELETE policies created for execution_audit_logs!
-- Without policies allowing UPDATE or DELETE, RLS denies these operations for all non-superusers.

-- ------------------------------------------------------------------------------
-- 8. Knowledge Documents & Chunks Policies
-- viewer, sdr, operator: SELECT
-- admin: ALL (upload, reindex, delete)
-- ------------------------------------------------------------------------------
CREATE POLICY knowledge_docs_select_policy ON knowledge_documents
    FOR SELECT USING (auth_role() IN ('viewer', 'sdr', 'operator', 'admin'));

CREATE POLICY knowledge_docs_admin_policy ON knowledge_documents
    FOR ALL USING (auth_role() = 'admin');

CREATE POLICY knowledge_chunks_select_policy ON knowledge_chunks
    FOR SELECT USING (auth_role() IN ('viewer', 'sdr', 'operator', 'admin'));

CREATE POLICY knowledge_chunks_admin_policy ON knowledge_chunks
    FOR ALL USING (auth_role() = 'admin');
