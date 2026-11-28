# LOW-LEVEL DESIGN (LLD)

**System Name:** Autonomous Business Operations Agent & Platform  
**Document Reference:** LLD-OPS-AUTO-2026-V1.0  
**Author:** Tech Lead & Senior AI Engineer  
**Audience:** Backend Developers, AI/Agent Engineers, QA, DevOps  
**Status:** Approved for Implementation  
**Version:** 1.0  
**Date:** November 2026  

---

## 1. Component Design (C3 View)

The C3 view breaks down the internal components of the **Agent Orchestration Service** container (as shown in Masterclass Slide 12).

```
+----------------------------------------------------------------------------------------------------+
|                      C3: AGENT SERVICE INTERNAL COMPONENT ARCHITECTURE                             |
|                                                                                                    |
|  [FastAPI Controller Layer]                                                                        |
|  +-----------------------------------------------------------------------------------------------+ |
|  | • Webhook Controller (POST /inbound/email)   • HITL Approval Controller (POST /approvals)     | |
|  | • Operations Dashboard Controller            • Health & Telemetry Controller                  | |
|  +-----------------------------------------------┬-----------------------------------------------+ |
|                                                  │ Validated Event Stream                          |
|                                                  ▼                                                 |
|  [State & Workflow Management]                                                                     |
|  +-----------------------------------------------------------------------------------------------+ |
|  | LangGraph State Engine                                                                        | |
|  | • StateSchema (TypedDict with Ingestion, Research, CRM, Knowledge, Draft, HITL tokens)       | |
|  | • RedisSaver Checkpointer (Durable state persistence across nodes)                            | |
|  | • Workflow Supervisor Node (Planning, conditional routing, execution orchestration)          | |
|  +---------------------------------------┬-------------------------------------------------------+ |
|                                          │ Dispatches Tasks                                        |
|                                          ▼                                                         |
|  [Specialist Agent Modules]                                                                        |
|  +-----------------------------------------------------------------------------------------------+ |
|  | 1. Email Agent       | 2. Research Agent   | 3. CRM Agent        | 4. Knowledge Agent         | |
|  | (Parse, Tokenize,    | (Domain Extraction, | (Contact Matching,  | (Vector RAG, Dense/Sparse, | |
|  | Draft, Format)       | Tavily/Web Enrich)  | Salesforce CRUD)    | Grounding Validator)       | |
|  | --------------------+---------------------+---------------------+--------------------------- | |
|  | 5. Calendar Agent    | 6. Document Agent   | 7. Follow-Up Agent  | 8. Guardrail Agent         | |
|  | (Free/Busy, Slot     | (PDF Dossiers, Exec | (Cron Check, Auto-  | (Input/Output Safety,      | |
|  | Generation, Invites) | Briefing Packets)   | Resend, Deadlines)  | PII Masking, Hallucination)| |
|  +---------------------------------------┬-------------------------------------------------------+ |
|                                          │ Executes Typed Actions                                  |
|                                          ▼                                                         |
|  [Tool & MCP Integration Layer]                                                                    |
|  +-----------------------------------------------------------------------------------------------+ |
|  | • MCP Client Adapter (Salesforce MCP, Google Calendar MCP, Tavily Search MCP)                 | |
|  | • Model Gateway Client (LiteLLM / Custom Routing with Semantic Cache & Fallbacks)             | |
|  | • Database Client Layer (SQLAlchemy 2.0 Async, Redis AsyncIO, pgvector vector client)          | |
|  +-----------------------------------------------------------------------------------------------+ |
|                                                                                                    |
+----------------------------------------------------------------------------------------------------+
```

---

## 2. LangGraph State Machine & Orchestration

### 2.1 State Schema Definition (Python / Pydantic)
```python
from typing import Annotated, Dict, List, Literal, Optional, Any
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
import operator

class AgentState(TypedDict):
    # Execution Tracking
    task_id: str
    session_id: str
    current_node: str
    status: Literal["RUNNING", "WAITING_APPROVAL", "COMPLETED", "FAILED"]
    
    # Inbound Payload
    inbound_email: Dict[str, Any]
    sender_domain: str
    intent: Literal["NEW_SALES_LEAD", "SUPPORT", "PARTNERSHIP", "VENDOR", "SPAM"]
    sentiment: Literal["POSITIVE", "NEUTRAL", "NEGATIVE", "FRUSTRATED"]
    urgency: Literal["P1_CRITICAL", "P2_HIGH", "P3_STANDARD"]
    
    # Enriched Research Intelligence (Research Agent)
    company_research: Optional[Dict[str, Any]]
    
    # CRM Historical Context (CRM Agent)
    crm_lead_id: Optional[str]
    crm_account_id: Optional[str]
    existing_contact: bool
    account_history_notes: List[str]
    
    # Qualification & ICP Score
    icp_score: int
    lead_tier: Literal["TIER_1_ENTERPRISE", "TIER_2_MIDMARKET", "TIER_3_SELFSERVE", "UNQUALIFIED"]
    
    # Internal Knowledge Grounding (Knowledge Agent)
    retrieved_citations: List[Dict[str, str]]
    knowledge_gap_detected: bool
    
    # Draft & Messaging (Email Agent)
    generated_draft_subject: str
    generated_draft_body: str
    confidence_score: float
    
    # Calendar & Scheduling (Calendar Agent)
    proposed_slots: List[str]
    meeting_link: Optional[str]
    
    # Human-in-the-Loop Governance
    hitl_required: bool
    hitl_reasons: List[str]
    human_approved: Optional[bool]
    human_modified_body: Optional[str]
    human_reviewer_id: Optional[str]
    
    # Execution Audit Trail
    audit_events: Annotated[List[Dict[str, Any]], operator.add]
    error_logs: Annotated[List[str], operator.add]
```

### 2.2 LangGraph Node Graph Construction
```python
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.redis import RedisSaver

def build_operations_graph(redis_client):
    builder = StateGraph(AgentState)

    # 1. Register Nodes
    builder.add_node("intake_and_classify", intake_node)
    builder.add_node("research_enrichment", research_node)
    builder.add_node("crm_history_lookup", crm_lookup_node)
    builder.add_node("knowledge_retrieval", knowledge_node)
    builder.add_node("lead_qualification", qualification_node)
    builder.add_node("response_generator", response_generator_node)
    builder.add_node("policy_and_guardrail_eval", policy_eval_node)
    builder.add_node("hitl_approval_wait", hitl_wait_node)
    builder.add_node("dispatch_and_sync", dispatch_sync_node)
    builder.add_node("log_and_close", audit_close_node)

    # 2. Define Edges & Flow
    builder.set_entry_point("intake_and_classify")

    # Conditional Routing after Classification
    def route_after_intake(state: AgentState):
        if state["intent"] == "SPAM":
            return "log_and_close"
        return "research_enrichment"

    builder.add_conditional_edges("intake_and_classify", route_after_intake)

    # Parallel Execution Pattern: Research -> CRM -> Knowledge
    builder.add_edge("research_enrichment", "crm_history_lookup")
    builder.add_edge("crm_history_lookup", "knowledge_retrieval")
    builder.add_edge("knowledge_retrieval", "lead_qualification")
    builder.add_edge("lead_qualification", "response_generator")
    builder.add_edge("response_generator", "policy_and_guardrail_eval")

    # Conditional Routing for Human-in-the-Loop Interception
    def route_policy_gate(state: AgentState):
        if state["hitl_required"] and not state.get("human_approved"):
            return "hitl_approval_wait"
        return "dispatch_and_sync"

    builder.add_conditional_edges("policy_and_guardrail_eval", route_policy_gate)

    # HITL Resume Node connects to Dispatch
    builder.add_edge("hitl_approval_wait", "dispatch_and_sync")
    builder.add_edge("dispatch_and_sync", "log_and_close")
    builder.add_edge("log_and_close", END)

    # Compile with durable Redis checkpointer
    checkpointer = RedisSaver(redis_client)
    return builder.compile(checkpointer=checkpointer, interrupt_before=["hitl_approval_wait"])
```

---

## 3. Database Schema and Storage Architecture (PostgreSQL 16)

```sql
-- Enable Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgvector";

-- 1. Accounts Table (Long-term Memory)
CREATE TABLE accounts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    domain VARCHAR(255) UNIQUE NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    industry VARCHAR(100),
    headcount_range VARCHAR(50),
    headquarters VARCHAR(100),
    tier VARCHAR(50) DEFAULT 'TIER_3_SELFSERVE',
    assigned_ae_id VARCHAR(100),
    account_dossier JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_accounts_domain ON accounts(domain);

-- 2. Inbound Inquiries Table
CREATE TABLE inquiries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id VARCHAR(100) UNIQUE NOT NULL,
    account_id UUID REFERENCES accounts(id),
    sender_email VARCHAR(255) NOT NULL,
    sender_name VARCHAR(255),
    subject TEXT,
    body_plain TEXT NOT NULL,
    intent VARCHAR(50) NOT NULL,
    sentiment VARCHAR(50),
    urgency VARCHAR(50),
    icp_score INT,
    status VARCHAR(50) DEFAULT 'PROCESSING',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_inquiries_task_id ON inquiries(task_id);
CREATE INDEX idx_inquiries_status ON inquiries(status);

-- 3. Human-in-the-Loop Approval Queue Table
CREATE TABLE hitl_approval_queue (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id VARCHAR(100) NOT NULL REFERENCES inquiries(task_id),
    deal_value_estimate NUMERIC(12, 2) DEFAULT 0.00,
    trigger_reasons JSONB NOT NULL,
    proposed_draft_subject TEXT NOT NULL,
    proposed_draft_body TEXT NOT NULL,
    cited_sources JSONB DEFAULT '[]',
    status VARCHAR(50) DEFAULT 'PENDING', -- PENDING, APPROVED, MODIFIED, REJECTED
    assigned_operator_id VARCHAR(100),
    reviewed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_hitl_status ON hitl_approval_queue(status);

-- 4. Audit & Execution Logs Table
CREATE TABLE execution_audit_logs (
    id BIGSERIAL PRIMARY KEY,
    task_id VARCHAR(100) NOT NULL,
    node_name VARCHAR(100) NOT NULL,
    agent_name VARCHAR(100) NOT NULL,
    tool_called VARCHAR(100),
    input_payload JSONB,
    output_payload JSONB,
    execution_time_ms INT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_audit_task_id ON execution_audit_logs(task_id);

-- 5. Knowledge Chunks Table (Agentic RAG)
CREATE TABLE knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    document_title VARCHAR(255) NOT NULL,
    section_name VARCHAR(255),
    content TEXT NOT NULL,
    embedding vector(1536), -- Standard OpenAI / Gemini vector dimensionality
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_knowledge_embedding ON knowledge_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
```

---

## 4. API Specifications (FastAPI & Pydantic v2)

### 4.1 Inbound Email Webhook
* **Endpoint:** `POST /api/v1/inbound/email`
* **Request Schema:**
```json
{
  "message_id": "<CABa123@mail.gmail.com>",
  "sender": "alex.chen@cloudtech.io",
  "sender_name": "Alex Chen",
  "subject": "Inquiry regarding Enterprise API SLA and Volume Tiers",
  "body": "Hi team, we are planning a deployment across 600 seats. Does your platform offer 99.99% SLA and Okta SCIM?",
  "timestamp": "2026-11-28T18:40:00Z"
}
```
* **Response (202 Accepted):**
```json
{
  "status": "ACCEPTED",
  "task_id": "task_98f12a80_e9c1",
  "estimated_completion_seconds": 90,
  "telemetry_stream_url": "/api/v1/telemetry/stream/task_98f12a80_e9c1"
}
```

### 4.2 HITL Approval Endpoint
* **Endpoint:** `POST /api/v1/approvals/{task_id}/action`
* **Request Schema:**
```json
{
  "action": "APPROVE", 
  "operator_id": "user_sarah_sdr",
  "modified_draft_body": null,
  "override_reasons": "Verified pricing conforms to standard enterprise rate card."
}
```
* **Response (200 OK):**
```json
{
  "task_id": "task_98f12a80_e9c1",
  "status": "RESUMED_DISPATCHING",
  "dispatched_at": "2026-11-28T18:41:15Z"
}
```

---

## 5. Model Context Protocol (MCP) Tool Integration

The agent interfaces with external platforms via standard MCP tool servers:

```json
{
  "name": "salesforce_crm_mcp",
  "description": "Bi-directional Salesforce CRM integration for leads, accounts, and tasks",
  "tools": [
    {
      "name": "find_or_create_lead",
      "parameters": {
        "email": {"type": "string"},
        "first_name": {"type": "string"},
        "last_name": {"type": "string"},
        "company": {"type": "string"},
        "icp_score": {"type": "integer"}
      }
    },
    {
      "name": "log_lead_activity",
      "parameters": {
        "lead_id": {"type": "string"},
        "subject": {"type": "string"},
        "description": {"type": "string"},
        "activity_type": {"type": "string", "enum": ["Email", "Meeting", "Research"]}
      }
    }
  ]
}
```

---

## 6. Prompt Engineering & Guardrail Templates

### 6.1 Supervisor Intent Classification & Triage Prompt
```markdown
You are the Business Operations Supervisor. Your role is to analyze incoming business messages, extract structured intelligence, and assign an operational classification.

### INPUT DATA:
Sender: {sender_email} ({sender_name})
Subject: {subject}
Body:
{body_text}

### INSTRUCTIONS:
1. Extract intent: [NEW_SALES_LEAD, EXISTING_CUSTOMER_SUPPORT, PARTNERSHIP, VENDOR_SOLICITATION, SPAM_IRRELEVANT]
2. Assess sentiment: [POSITIVE, NEUTRAL, NEGATIVE, FRUSTRATED]
3. Assess urgency: [P1_CRITICAL, P2_HIGH, P3_STANDARD]
4. Identify if custom pricing discounts, legal terms, or volume commitments are requested.

Output strictly formatted JSON matching the `InquiryTriageResult` schema.
```

### 6.2 Knowledge Grounding & Anti-Hallucination Prompt
```markdown
You are the Knowledge Agent. Formulate answers to the prospective buyer's inquiries using ONLY the authorized context chunks provided below.

### AUTHORIZED CONTEXT:
{context_chunks}

### RULES:
1. Every claim must have an inline citation matching [Doc: {doc_title}, Sec: {section_name}].
2. If the context does not explicitly confirm a feature, response MUST state: "Our official documentation does not currently list native support for X; our solution architect can clarify custom capabilities during your discovery call."
3. NEVER guess or invent pricing, SLAs, or compliance guarantees.
```

---

## 7. Configuration, Secrets, and Environment Variables

```bash
# Application Configuration
APP_ENV=production
LOG_LEVEL=INFO
APP_HOST=0.0.0.0
APP_PORT=8000

# PostgreSQL & Redis Connections
DATABASE_URL=postgresql+asyncpg://app_user:${DB_PASSWORD}@postgres.internal:5432/bizops_db
REDIS_URL=redis://:${REDIS_PASSWORD}@redis.internal:6379/0

# LLM & Model Gateway
MODEL_GATEWAY_URL=https://gateway.internal:4000
FAST_MODEL_NAME=gemini-1.5-flash
REASONING_MODEL_NAME=claude-3-5-sonnet-20241022
OPENAI_API_KEY=${OPENAI_SECRET}
ANTHROPIC_API_KEY=${ANTHROPIC_SECRET}

# MCP & External Service Keys
SALESFORCE_CLIENT_ID=${SFDC_CLIENT_ID}
SALESFORCE_CLIENT_SECRET=${SFDC_CLIENT_SECRET}
GOOGLE_WORKSPACE_SERVICE_ACCOUNT_JSON=${GCP_SA_JSON}
TAVILY_API_KEY=${TAVILY_API_KEY}

# Operational Governance Thresholds
HITL_DEAL_VALUE_THRESHOLD=25000.00
MIN_CONFIDENCE_THRESHOLD=0.90
```

---

## 8. Logging, Metrics, and Observability

* **Prometheus Metrics Exposed:**
  * `bizops_inquiries_total{intent="NEW_SALES_LEAD"}`: Counter of total inbound inquiries.
  * `bizops_workflow_duration_seconds{status="SUCCESS"}`: Histogram of end-to-end processing latency.
  * `bizops_hitl_escalations_total{reason="DEAL_VALUE"}`: Counter of requests held for human review.
  * `bizops_model_tokens_total{model="claude-3-5-sonnet", direction="prompt"}`: Model Gateway token consumption counter.
* **Distributed Tracing:** Every execution session carries an `X-Trace-Id` across the FastAPI gateway, LangGraph state engine, MCP tool servers, and PostgreSQL queries, visualized in OpenTelemetry / Jaeger / Cloud Trace.

---

## 9. Testing and Evaluation Strategy

### 9.1 Evaluation Framework (Slide 19)
```
+----------------------------------------------------------------------------------------------------+
|                                    OFFLINE EVALUATION PIPELINE                                     |
|                                                                                                    |
|  [Golden Test Dataset] ──► [System Under Test] ──► [LLM-as-a-Judge (GPT-4o)] ──► [Quality Scorecard]|
|  (250 historical emails)   (LangGraph Engine)      Evaluates:                    * Groundedness: 98%|
|                                                    1. Groundedness (Faithfulness)* Safety Pass: 100%|
|                                                    2. Answer Relevance           * ICP Match: 96%   |
|                                                    3. Policy Compliance          * HITL Gate: 100%  |
+----------------------------------------------------------------------------------------------------+
```

* **Test Suite 1 (Unit & Mock Tests):** `pytest` covering Pydantic models, ICP qualification calculation, prompt assembly, and tool schema validation.
* **Test Suite 2 (LangGraph Integration Tests):** Executes the full state machine using in-memory SQLite and mock MCP tool servers.
* **Test Suite 3 (Golden Dataset Eval in CI):** 250 curated, real-world customer email scenarios run against the system during GitHub Actions CI builds; merges blocked if ground truth score $< 95\%$.
