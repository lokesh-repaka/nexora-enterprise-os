/**
 * Canonical TypeScript API Contract Types for NEXORA OCC (Phase 12 Task P12-2).
 *
 * Mirrors every route and schema in docs/API_CONTRACT.md and backend/app/schemas/.
 * Invariant: All monetary fields (deal_value_estimate, estimated_acv, annual_revenue)
 * are typed strictly as `string` to preserve backend Decimal(12,2) precision.
 */

export type UserRole = "viewer" | "sdr" | "operator" | "admin";

export type WorkflowStatus =
  | "ACCEPTED"
  | "PENDING"
  | "RUNNING"
  | "PAUSED_HITL"
  | "COMPLETED"
  | "ARCHIVED_SPAM"
  | "REJECTED"
  | "FAILED"
  | "CANCELLED";

export type ApprovalStatus =
  | "PENDING"
  | "APPROVED"
  | "REJECTED"
  | "MODIFIED"
  | "EXPIRED";

export type WorkflowEventType =
  | "node_start"
  | "node_transition"
  | "tool_call"
  | "hitl_paused"
  | "workflow_complete"
  | "node_error";

export interface ApiErrorEnvelope {
  detail: string;
  error_code?: string;
  request_id?: string | null;
  trace_id?: string | null;
  timestamp?: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

// --- Group 1: System & Health ---

export interface HealthLivenessResponse {
  status: string;
  service: string;
  version: string;
}

export interface ServiceReadinessStatus {
  status: string;
  dialect?: string;
  type?: string;
  backend?: string;
  provider?: string;
  model?: string;
  error?: string;
}

export interface HealthReadinessResponse {
  status: string;
  services: Record<string, ServiceReadinessStatus>;
  timestamp: string;
}

// --- Group 2: Identity & Authentication ---

export interface UserProfile {
  id: string;
  email: string;
  name: string;
  role: UserRole;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RefreshTokenRequest {
  refresh_token: string;
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

// --- Group 3: Inbound Webhooks & Workflow Orchestration ---

export interface InboundEmailRequest {
  message_id?: string;
  sender: string;
  recipient?: string;
  subject: string;
  body_text: string;
  received_at?: string;
}

export interface InboundEmailResponse {
  session_id: string;
  status: "ACCEPTED";
  telemetry_stream_url: string;
  status_poll_url: string;
  trace_id: string | null;
}

export interface WorkflowSessionSummary {
  id: string;
  task_id: string;
  status: WorkflowStatus | string;
  state: string;
  current_node: string | null;
  checkpoint_id: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkflowSessionDetail extends WorkflowSessionSummary {
  inquiry_id: string | null;
  lead_score: number | null;
  lead_tier: string | null;
  estimated_acv: string | null;
  requires_hitl: boolean;
  hitl_reason: string | null;
  hitl_reasons: string[];
  citations: string[];
  node_history: string[];
  intent: string | null;
  sentiment: string | null;
  urgency: string | null;
  assigned_ae_name: string | null;
  draft_subject: string | null;
  draft_response: string | null;
  state_snapshot: Record<string, unknown>;
}

export interface WorkflowEvent {
  event_id: string;
  event_type: WorkflowEventType;
  task_id: string;
  workflow_session_id: string | null;
  trace_id: string | null;
  node: string | null;
  agent: string | null;
  tool: string | null;
  duration_ms: number | null;
  payload: Record<string, unknown>;
  timestamp: string;
}

// --- Group 4: Human-In-The-Loop (HITL) Governance & Approvals ---

export interface CitedSource {
  doc_id?: string;
  section?: string;
  citation_str?: string;
  content?: string;
  score?: number;
}

export interface HitlApprovalItem {
  id: string;
  task_id: string;
  workflow_session_id: string | null;
  inquiry_id: string | null;
  deal_value_estimate: string;
  trigger_reasons: string[];
  proposed_draft_subject: string;
  proposed_draft_body: string;
  cited_sources: CitedSource[];
  status: ApprovalStatus | string;
  assigned_operator_id: string | null;
  operator_notes: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ApprovalApproveRequest {
  notes?: string | null;
}

export interface ApprovalRejectRequest {
  reason: string;
}

export interface ApprovalModifyRequest {
  revised_draft_text: string;
  revised_draft_subject?: string | null;
  notes?: string | null;
}

export interface ApprovalDecisionResponse {
  id: string;
  status: ApprovalStatus | string;
  task_id: string;
  actor: string;
  resumed: boolean;
  notes: string | null;
}

// --- Group 5: Accounts & Contacts (CRM Dossiers) ---

export interface ContactRecord {
  id: string;
  account_id: string;
  email: string;
  full_name: string | null;
  title: string | null;
  phone: string | null;
  is_primary: boolean;
  created_at: string;
  updated_at: string;
}

export interface AccountSummary {
  id: string;
  name: string;
  domain: string;
  industry: string | null;
  employee_count: number | null;
  tier: string | null;
  annual_revenue: string | null;
  created_at: string;
  updated_at: string;
}

export interface AccountDetail extends AccountSummary {
  contacts: ContactRecord[];
  metadata?: Record<string, unknown>;
}

// --- Group 6: Knowledge Base & RAG Ingest ---

export interface KnowledgeDocumentItem {
  id: string;
  doc_id: string;
  title: string;
  source_filename: string | null;
  file_type: string | null;
  content_sha256: string | null;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeUploadResponse {
  document_id: string;
  doc_id: string;
  title: string;
  chunks_created: number;
  sha256: string;
}

export interface KnowledgeDeleteResponse {
  deleted: boolean;
  document_id: string;
}

// --- Group 7: DevOps & Autonomous Deployment Guardrails ---

export interface DevOpsTelemetryRequest {
  pipeline_id: string;
  commit_sha: string;
  branch: string;
  telemetry_type: "TERRAFORM_PLAN" | "PYTEST_FAILURE" | "CI_LOG";
  raw_log_content: string;
}

export interface DevOpsTelemetryResponse {
  plan_id?: string;
  root_cause_summary: string;
  risk_severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  requires_human_approval: boolean;
}

export interface DevOpsPlanApprovalResponse {
  status: "APPROVED";
  plan_id: string;
  authorized_at: string;
}

// --- Group 8: Audit Logging & Observability ---

export interface ExecutionAuditLogEntry {
  id: number;
  task_id: string;
  workflow_session_id: string | null;
  node_name: string;
  agent_name: string;
  tool_called: string | null;
  input_payload: Record<string, unknown> | null;
  output_payload: Record<string, unknown> | null;
  execution_time_ms: number | null;
  trace_id: string | null;
  created_at: string;
}
