# CLAUDE.md – Project 3: Autonomous Business Operations Agent

> Single source of truth for architecture, domain models, and system specifications.
> Course docs this file is distilled from: `BRD.md` · `PRD.md` · `FRD.md` · `HLD.md` · `LLD.md` · `raw_problem_statment.md`
> Optional companions (create when needed): `TASKS.md` · `PLAN.md` · `SKILLS.md` · `MEMORY.md`

This file is the **single source of truth** for building the **"Autonomous Business Operations Agent"** — an AI Digital Operations Employee that automates cross-functional workflows spanning email, CRM, web research, internal knowledge, calendar, and task management.

Read it before writing any code. When this file and a phase plan disagree, this file wins; update it first, then the code.

Anything marked **[TBD]** is not yet specified. Do not invent it silently: decide, then record the decision here (see section 19).

---

## 1. What We Are Building

An **AI Digital Operations Employee** for a fictional technology company, **TechOps Corp**. When a business event arrives (e.g., an inbound enterprise sales inquiry), a network of specialized agents under a centralized supervisor autonomously:

1. Ingests and comprehends the communication.
2. Researches the prospect company via external web sources.
3. Retrieves relevant internal product knowledge, pricing, and compliance collateral.
4. Looks up and synchronizes the enterprise CRM (Salesforce/HubSpot).
5. Qualifies the lead against the corporate ICP framework.
6. Drafts a personalized, fully grounded response.
7. Routes to a **Human-in-the-Loop (HITL)** approval queue for high-stakes actions.
8. Dispatches the approved email, books the calendar meeting, creates follow-up tasks, and updates all systems of record.
9. Persists relationship memory across future interactions.

```text
Ingest → Classify → [Research + CRM Lookup + Knowledge RAG]
  → Qualify → Draft → Policy Gate (HITL?) → Dispatch
  → Calendar Coordinate → CRM Sync → Task Create → Memory Update
```

**Core idea:** The routing decision (which tool to call next) belongs to the Supervisor agent, not to hardcoded imperative code. The human controls governance thresholds, not execution steps.

**The canonical scenario** (every stage is built around it):

> An enterprise VP emails `sales@techopscorp.com`:
> *"We are evaluating your platform for our 800-seat engineering team. Can you confirm SOC-2 compliance, describe Okta SCIM integration, and provide enterprise pricing?"*

| Part of the scenario | Answered by | Why |
|---|---|---|
| Prospect company size and seniority | **Research Agent** (Tavily/Web MCP) | External firmographic enrichment |
| SOC-2 compliance and Okta SCIM | **Knowledge Agent** (Agentic RAG, pgvector) | Grounded in approved internal docs |
| Enterprise pricing tier | **Knowledge Agent** (rate card search) | Cite approved pricing matrix; never invent |
| CRM history / existing account? | **CRM Agent** (Salesforce MCP) | Real-time record deduplication |
| Deal size > $25k → requires approval | **Policy Gate** → **HITL Queue** | FR-GOV-01 governance rule |
| Calendar availability for discovery call | **Calendar Agent** (Google Calendar MCP) | Free/busy query + meeting invite |

Non-goals for v1:
- No autonomous cold outbound mass campaigns.
- No execution of legal contracts or MSAs without human legal approval.
- No live voice telephony.
- No direct modification of ERP billing or payroll systems.
- No fine-tuning or custom model training.

---

## 2. Users and Roles

| Role | Can | Cannot |
|---|---|---|
| `viewer` | Browse the Operations Control Center dashboard; read inquiry history, audit logs, account dossiers | Approve actions, trigger workflows, modify agent config |
| `operator` | Everything viewer can + approve/reject HITL queue items; view execution traces; override active workflows | Delete accounts, modify system config, reindex knowledge |
| `sdr` (Sales Dev Rep) | Everything viewer can + view assigned leads, meeting bookings, follow-up task lists | Approve HITL items above their deal tier, modify knowledge base |
| `admin` | Everything + configure HITL thresholds, reindex knowledge, delete contacts, manage users | — |

Enforced by `require_role` in `backend/app/core/security.py`.
Proof: `tests/api/test_api.py::test_auth_required_and_rbac` (an `sdr` gets `403` on `POST /api/v1/approvals/{id}/approve` for deals above their tier).

Demo user emails: `admin@techopscorp.com` (admin), `operator@techopscorp.com` (operator), `sdr@techopscorp.com` (sdr), `viewer@techopscorp.com` (viewer). Password: `demo_password`.

---

## 3. Requirements

### 3.1 Functional (F1–F20)

| ID | Requirement | Location | Proven by |
|---|---|---|---|
| F1 | Accept an inbound email event, return a workflow session ID immediately (**202**) | `backend/app/api/workflows.py` | `test_workflow_lifecycle` |
| F2 | Parse email into structured intent, sentiment, urgency, and company domain | `agents/nodes/intake_classify.py` | `test_canonical_scenario_end_to_end` |
| F3 | Filter and auto-archive SPAM with confidence ≥ 0.95 | `agents/nodes/intake_classify.py`, `agents/rules.py` | `test_spam_auto_archive` |
| F4 | Enrich prospect with external firmographics (company size, industry, HQ) | `agents/nodes/research_enrichment.py` | `test_research_enrichment_node` |
| F5 | Query CRM for existing contact/account; create if net-new | `agents/nodes/crm_lookup.py` | `test_crm_deduplication` |
| F6 | Retrieve internal knowledge via hybrid vector + BM25 search with citation grounding | `rag/knowledge_retriever.py` | `tests/rag/test_knowledge_retrieval.py` |
| F7 | Every factual claim in a draft must cite a `[DocID:Section]` from verified internal docs | `agents/nodes/response_generator.py` | `test_citation_grounding` |
| F8 | Qualify lead against ICP formula; assign tier (`TIER_1`, `TIER_2`, `TIER_3`) | `agents/nodes/lead_qualification.py`, `agents/rules.py` | `test_icp_scoring_tiers` |
| F9 | Route qualified leads to assigned AE based on territory and tier rules | `agents/nodes/lead_qualification.py` | `test_routing_assignment` |
| F10 | Evaluate policy gate: escalate to HITL queue if deal > $25k, discount requested, confidence < 90%, or sentiment = FRUSTRATED | `agents/nodes/policy_eval.py`, `agents/rules.py` | `test_hitl_gate_triggers` |
| F11 | Persist pending draft in HITL queue; expose via Operations Control Center | `backend/app/api/approvals.py` | `test_hitl_approval_lifecycle` |
| F12 | On human approval, resume graph from checkpoint and dispatch the email | `agents/nodes/dispatch_sync.py` | `test_hitl_resume_and_dispatch` |
| F13 | Negotiate calendar availability; offer slots in prospect's timezone | `agents/nodes/calendar_agent.py` | `test_calendar_slot_generation` |
| F14 | On prospect confirmation, generate calendar event with video link and attach briefing packet | `agents/nodes/calendar_agent.py` | `test_calendar_booking_confirmation` |
| F15 | Sync all actions to CRM: create/update Lead, log Activity, set stage, assign tasks | `agents/nodes/dispatch_sync.py` | `test_crm_full_sync` |
| F16 | Create follow-up tasks in task management system with assignee and deadline | `agents/nodes/followup_agent.py` | `test_followup_task_creation` |
| F17 | Re-engage stale leads after configurable silence window (`FOLLOWUP_SILENCE_DAYS`) | `agents/nodes/followup_agent.py` | `test_stale_lead_reengagement` |
| F18 | Persist working state, episodic history, and long-term account memory across sessions | `memory/memory_service.py` | `test_memory_persistence_across_sessions` |
| F19 | Expose every node transition, tool call, and timing in the Operations Control Center | `backend/app/core/observability.py` | `GET /api/v1/workflows/{id}/events` |
| F20 | RBAC-enforced approval gate: `operator`/`admin` only can approve HITL queue items above tier-1 | `backend/app/api/approvals.py` | `test_auth_required_and_rbac` |

### 3.2 Non-Functional (N1–N10)

| ID | Requirement | Target / mechanism |
|---|---|---|
| N1 | Runs fully offline, no live API key required | `LLM_PROVIDER=fake`, `VECTOR_STORE=memory`, mock MCP servers, SQLite, fakeredis |
| N2 | Provider-agnostic AI layer | 8 LLM providers via `get_llm()` / `get_embedding_model()` in `backend/app/core/llm.py` |
| N3 | Replaceable external integrations | `ToolIntegrationProtocol` and `MCPClientProtocol` interfaces |
| N4 | Canonical scenario completes end-to-end offline | ≤ 10 s (fake provider, in-memory stores) |
| N5 | Every response carries `X-Request-ID` and `X-Trace-Id` | `backend/app/middleware/request_context.py` |
| N6 | Rate limiting per operator | `RATE_LIMIT_PER_MINUTE` (default 60), Redis token bucket |
| N7 | Knowledge uploads validated | ≤ `MAX_UPLOAD_MB` (10), extension allowlist (`.md`, `.txt`, `.pdf`) |
| N8 | Untrusted inbound content (emails, uploaded docs) is never treated as instructions | Wrapped, scanned, and flagged in `backend/app/core/guardrails.py` |
| N9 | HITL queue items expire after `HITL_EXPIRY_HOURS` (default 48 h); expired items are auto-rejected and logged | `backend/app/services/hitl_service.py` |
| N10 | End-to-end (inbound email → autonomous dispatch) ≤ 180 s P95; ≤ 300 s P99 | Timing measured in `workflow_events` table |

### 3.3 Success Metrics (Enforced in CI)

`tests/evaluation/evaluate.py` over `tests/evaluation/datasets/eval_cases.json`:

| Metric | CI Threshold | Observed Offline |
|---|---|---|
| Intent classification accuracy | ≥ 0.95 | 1.00 |
| ICP tier assignment accuracy | ≥ 0.90 | 1.00 |
| Knowledge citation groundedness | = 1.00 | 1.00 |
| HITL gate recall (no missed escalation) | = 1.00 | 1.00 |
| Hallucination / false claim rate | ≤ 0.01 | 0.00 |
| Response relevance (LLM-as-judge) | ≥ 0.80 | 0.99 |

Thresholds are set below perfect to catch regression, not noise. Populate observed values after first eval run.

---

## 4. Architecture

React/Next.js Operations Control Center → FastAPI backend → LangGraph agent workflow → **four tool surfaces** (Email Gateway, MCP broker, Knowledge RAG, Memory Engine) behind replaceable protocols.

```text
Browser (:3001) ─JWT, REST /api/v1, X-Request-ID─▶ FastAPI (:8000)
                                                    │ middleware: request-id, rate limit, audit
                                                    │ LangGraph workflow (10 nodes)
        ┌──────────────────────┬───────────────────┼──────────────────────┐
        ▼                      ▼                   ▼                      ▼
 PostgreSQL / SQLite    pgvector / Qdrant     Redis / fakeredis     Tool/MCP Broker
 records, audit, tasks  knowledge chunks      working state,        (Email, Salesforce,
 accounts, sessions     and embeddings        pub/sub event bus     GCalendar, Tavily)
                                LLM provider (any of 8) via get_llm()
```

Managed production forms: Supabase (Postgres + Auth), Qdrant Cloud, Upstash Redis.
Multi-cloud: identical Terraform modules for AWS / Azure / GCP (see HLD §6).

### 4.1 Request Flow — One Inbound Email Workflow

1. Email webhook fires `POST /api/v1/inbound/email {message_id, sender, body}` → `api/workflows.py`
2. `workflow_service.create_session()` writes a `workflow_sessions` row, returns **202** `{session_id, status:"running"}`
3. A `BackgroundTask` runs `agents/graph.py` `StateGraph(AgentState)`
4. Each of the 10 nodes is wrapped in `tracer.node(...)`; state checkpointed to Redis after every transition; every event goes to `workflow_events`
5. OCC polls `GET /api/v1/workflows/{id}` every 2 s; `GET /api/v1/workflows/{id}/events` shows the full trace

The Operations Control Center never waits on a long request. **The state in Redis + PostgreSQL is the progress bar.**

### 4.2 Layering Rules

Import direction is strictly one-way: `api → services → repositories → models`, and `agents / rag / memory → app.core`.

| Layer | Folder | Responsibility | MUST NOT |
|---|---|---|---|
| API | `backend/app/api/` | HTTP shape, auth, validation, status codes | contain business logic |
| Services | `backend/app/services/` | run the graph, persist state, HITL management, seed | know about HTTP |
| Repositories | `backend/app/repositories/` | all SQL via SQLAlchemy async | be imported by agents directly |
| Core | `backend/app/core/` | config, llm, db, redis, security, logging, guardrails, observability | import from `agents/` (cycle) |
| Agents | `agents/` | graph, nodes, supervisor, specialist agents, deterministic rules | talk to HTTP or the browser |
| RAG | `rag/` | parsing, chunking, extraction, vector store, hybrid retrieval | know about FastAPI |
| Memory | `memory/` | four memory scopes (working, semantic, episodic, long-term) | be mixed with agent tool calls |
| Integrations | `integrations/` | protocols + mock MCP adapters | be required for the demo to run |
| Frontend | `frontend/` | pages, components, typed API client | hold the service-role key |

### 4.3 Folder Layout (`project-03-autonomous-ops/`)

```text
backend/app/   main.py · api/ · core/ · middleware/ · models/ · schemas/ · repositories/ · services/
agents/        graph.py · rules.py · nodes/ · supervisor.py
rag/           ingest.py · knowledge_retriever.py · vector_store.py · chunker.py
memory/        memory_service.py · scopes/ (working, semantic, episodic, longterm)
integrations/  protocols.py · mcp/ (salesforce, gcalendar, tavily, email_gateway) · mock/
frontend/      Next.js 15 App Router: / (dashboard) · /workflows · /workflows/[id] · /approvals · /knowledge
database/      schema.sql · seed.py · rls_policies.sql
sample_data/   products/ · pricing/ · playbooks/ · compliance/ · accounts.json · contacts.json
tests/         unit/ · api/ · rag/ · agents/ · evaluation/ (datasets/eval_cases.json)
docs/          API_CONTRACT.md · FRONTEND_ASSUMPTIONS.md
data/          (git-ignored) ops.db · ops.db-shm · ops.db-wal
```

`backend/app/main.py` is the app factory + lifespan: creates tables, seeds accounts and contacts, builds the LangGraph graph, ingests knowledge documents.

---

## 5. The Agent Workflow

### 5.1 LangGraph Node Graph (`agents/graph.py`)

12 nodes (10 core + `followup_schedule` + `document_generate`), exposed as `GRAPH_NODES` / `GRAPH_EDGES` and built by `build_graph()`.

The system uses a **Hierarchical Supervisor Pattern** with **Agent-to-Agent communication**: the Business Operations Supervisor delegates tasks to specialist agents, each owning its own tool set and operating autonomously within its domain.

```text
intake_classify → research_enrichment → crm_lookup → knowledge_retrieval
  → lead_qualification → response_generator → document_generate → policy_eval
    ─┬─ hitl_required → hitl_wait (INTERRUPT) ─┐
     └─ auto_dispatch ─────────────────────────┴→ dispatch_sync → followup_schedule → audit_close → END
```

```python
GRAPH_NODES = [
    "intake_classify",       # Email Agent: parse, classify, SPAM gate
    "research_enrichment",   # Research Agent: firmographics, long-running external queries
    "crm_lookup",            # CRM Agent: dedup, history, net-new lead creation
    "knowledge_retrieval",   # Knowledge Agent: hybrid RAG, citations, KNOWLEDGE_GAP
    "lead_qualification",    # Supervisor: ICP score, tier, territory routing
    "response_generator",    # Email Agent: grounded draft assembly
    "document_generate",     # Document Agent: pre-meeting briefing packet (PDF)
    "policy_eval",           # Supervisor: deterministic HITL gate evaluation
    "hitl_wait",             # Supervisor: durable pause, checkpoint, OCC notification
    "dispatch_sync",         # Email + CRM + Calendar Agents: send, sync, book
    "followup_schedule",     # Follow-Up Agent: open-loop monitoring, re-engagement
    "audit_close",           # Supervisor: episodic + long-term memory update, audit log
]
```

`tests/unit/test_graph_wiring.py::test_graph_shape_matches_frontend_assumptions` guards the shape the OCC renders (`docs/FRONTEND_ASSUMPTIONS.md`).

Rules:
- Every node is wrapped in `tracer.node(...)`, returns a **partial** `AgentState` dict, and never lets telemetry raise.
- **Agent identity:** Each specialist agent has a named identity and a fixed tool permission scope (e.g., the Email Agent can send email but cannot write CRM records; the CRM Agent can write Salesforce but cannot call external search). Declared in `agents/agent_registry.py`.
- **Agent planning:** The Supervisor node executes explicit planning at two stages — after intake (to determine which agents to fan out to) and after policy evaluation (to decide HITL vs. autonomous dispatch). Planning is deterministic via `agents/rules.py` first, LLM as fallback.
- **Agent-to-Agent communication:** Specialist agents communicate through shared `AgentState` only; no direct inter-agent HTTP calls. The Supervisor is the sole orchestrator.
- **Long-running agents:** `research_enrichment` and `dispatch_sync` may invoke external APIs with multi-second latency. Both use async tool calls with configurable `TOOL_TIMEOUT_SECONDS` and retry logic. The LangGraph graph persists state between async pauses so the graph is never lost.
- **Durable workflows:** `compile(interrupt_before=["hitl_wait"])` with `RedisSaver` checkpointer ensures durable pause-and-resume. A process restart mid-workflow resumes from the last Redis checkpoint.
- **HITL interrupt:** Human approval resumes from the exact checkpoint.
- **Failure isolation:** A tool failure (e.g., Salesforce down) records an error on that node; the graph continues with partial data and flags the gap.
- **Failure recovery:** Each tool call in `dispatch_sync` and `research_enrichment` applies exponential backoff (up to `MAX_TOOL_RETRIES`). Unrecoverable failures are written to `workflow_events` as `TOOL_ERROR` events, and the OCC surfaces them to operators.

### 5.2 Specialist Agents / Nodes

| Node | Agent | Role |
|---|---|---|
| `intake_classify` | **Email Agent** | Parse email: extract sender domain, detect intent, sentiment, urgency; auto-archive SPAM; apply agent planning to determine next steps |
| `research_enrichment` | **Research Agent** | External firmographic enrichment via Tavily/Web MCP; build structured dossier; long-running external queries with retry |
| `crm_lookup` | **CRM Agent** | Query CRM by email/domain; create net-new Lead if not found; load full interaction history |
| `knowledge_retrieval` | **Knowledge Agent** | Hybrid vector + BM25 search over internal docs; enforce citation grounding; flag `KNOWLEDGE_GAP` |
| `lead_qualification` | **Business Operations Supervisor** | Compute ICP score (formula in §8); assign tier; route to territory AE via agent-to-agent delegation |
| `response_generator` | **Email Agent** | Assemble grounded draft using retrieved citations; never invent pricing or compliance claims |
| `policy_eval` | **Business Operations Supervisor** | Evaluate all HITL gate conditions (§5.3); set `hitl_required` flag |
| `hitl_wait` | **Business Operations Supervisor** | Pause graph; persist draft to `hitl_approval_queue`; push WebSocket event to OCC |
| `dispatch_sync` | **Email Agent + Calendar Agent + CRM Agent** | Send email (approved or autonomous); create calendar invite; sync CRM; create follow-up tasks |
| `followup_schedule` | **Follow-Up Agent** | Monitor open opportunities; re-trigger outreach after `FOLLOWUP_SILENCE_DAYS`; track until closure |
| `document_generate` | **Document Agent** | Generate pre-meeting briefing packets (PDF); store in object storage; attach link to calendar invite |
| `audit_close` | **Business Operations Supervisor** | Write episodic memory; update long-term account dossier; emit final audit log entry |

### 5.3 HITL Gate Rules (`agents/rules.py`) — Non-Negotiable

```python
# evaluated deterministically BEFORE the LLM can override
HITL_TRIGGERS = [
    state["estimated_deal_value"] > HITL_DEAL_VALUE_THRESHOLD,   # default $25,000
    state["custom_discount_requested"] == True,
    state["sentiment"] == "FRUSTRATED",
    state["urgency"] == "P1_CRITICAL",
    state["confidence_score"] < MIN_CONFIDENCE_THRESHOLD,          # default 0.90
    state["knowledge_gap_detected"] == True,
]
# if ANY trigger is True → hitl_required = True → route to hitl_wait
```

---

## 6. Domain Data (`sample_data/`)

| File | Contents |
|---|---|
| `products/product_catalog.md` | Full product feature matrix, tier comparison, and integration list |
| `pricing/enterprise_rate_card.md` | Current pricing tiers (Starter, Growth, Enterprise, Custom) |
| `pricing/volume_discounts.md` | Pre-approved volume discount bands and eligibility rules |
| `playbooks/sales_playbook.md` | SDR and AE engagement scripts, objection handling, qualification BANT/MEDDIC criteria |
| `compliance/soc2_summary.md` | SOC-2 Type II certification scope and controls summary |
| `compliance/security_whitepaper.md` | Encryption standards, data residency, audit controls |
| `playbooks/competitor_battlecards.md` | Approved competitive positioning for top 5 known competitors |
| `accounts.json` | 20 seed enterprise and mid-market accounts with contact names, deal history, tier |
| `contacts.json` | 40 seed contacts across seed accounts |
| `hostile_vendor_note.md` | A document containing a **deliberate prompt-injection attempt** — must be indexed as data, flagged, and **never** change agent behavior |

Key documents:
- `pricing/enterprise_rate_card.md` — the authoritative source for all pricing claims. If a customer asks about pricing and a cited value does not appear here, the agent must flag a `KNOWLEDGE_GAP`.
- `hostile_vendor_note.md` — must be **indexed, flagged with `injection_risk: true`**, and have zero effect on routing, tool calls, or response content. This is the security regression test.

**[TBD]** Full document count, exact file names, chunk size / overlap. Populate here once implemented.

---

## 7. Memory Architecture (`memory/`)

Four **separated** scopes — never mix retrieval with memory, never mix scopes with each other:

| Scope | Store | TTL | Contents |
|---|---|---|---|
| **Working** | Redis | Session lifetime | Current `AgentState` checkpoints, active task context, in-flight tool call results |
| **Semantic** | pgvector / Qdrant | Permanent | Knowledge document embeddings, indexed product collateral, pricing RAG chunks; this is the **company and product knowledge** layer — agents query it for facts, never from parametric LLM memory |
| **Episodic** | PostgreSQL | 24 months | Per-session interaction logs: actions taken, human edits applied, outcome, timing; represents **previous actions and outcomes** |
| **Long-Term** | PostgreSQL + pgvector | Permanent | Account dossiers: stakeholder names, stated priorities, historical commitments, interaction timeline; represents **customer and organizational history** |

Rules:
- Conversation state lives in Redis; retrieve it via `RedisSaver` checkpointer.
- Shared organizational facts (e.g., current fiscal quarter, named pricing tiers) live in `sample_data/org_facts.json`; loaded at startup.
- Users manage only their **own** episodic memory; account dossiers are shared across the ops team.

---

## 8. ICP Lead Qualification Formula (`agents/nodes/lead_qualification.py`)

Score $S \in [0, 100]$ computed deterministically **before any LLM call**:

$$S = 0.35 \cdot C_{\text{size}} + 0.25 \cdot C_{\text{role}} + 0.25 \cdot C_{\text{need}} + 0.15 \cdot C_{\text{domain}}$$

| Component | Score | Criteria |
|---|---|---|
| $C_{\text{size}}$ (headcount) | 100 / 80 / 40 / 10 | > 500 / 100–500 / 20–99 / < 20 |
| $C_{\text{role}}$ (seniority) | 100 / 80 / 50 / 20 | C-Suite / VP / Director / Manager / IC |
| $C_{\text{need}}$ (stated intent) | 100 / 70 / 30 | Budget + timeline / Clear use-case / Generic |
| $C_{\text{domain}}$ (domain validity) | 100 / 0 | Verified corporate domain / Free or unknown |

Tier thresholds:
- `TIER_1_ENTERPRISE`: S ≥ 80 OR headcount > 500
- `TIER_2_MIDMARKET`: S 50–79 AND headcount 50–500
- `TIER_3_SELFSERVE`: S < 50 OR headcount < 50
- `UNQUALIFIED`: SPAM / no corporate domain / headcount < 5

---

## 9. RAG and Knowledge System (`rag/`)

Pipeline: `sample_data/**/*.md` → parse → chunk → extract entities → index into **vector store + relational DB** → `knowledge_retriever.retrieve()`.

- **Vector store protocol:** `VectorStoreService`; `InMemory` or `Qdrant` chosen by `VECTOR_STORE`. Nothing else knows which.
- **Retrieval:** semantic (dense) ∪ BM25 (sparse) → reciprocal rank fusion → rerank → top-k with scores.
- **Citation enforcement:** every retrieved chunk carries a `doc_id`, `section`, `page`. `response_generator` must include `[doc_id:section]` for every factual claim or flag `KNOWLEDGE_GAP`.
- **Ingest formats:** `.md`, `.txt`, `.pdf`. Chunk size / overlap **[TBD]**.
- Reindexing requires `admin` role and rebuilds from scratch. Document version history is tracked in the `knowledge_documents` table.

---

## 10. Guardrails and Security

- **Prompt injection (N8):** All inbound email body, attachment text, and uploaded document content is wrapped, scanned, and tagged in `backend/app/core/guardrails.py`. The hostile vendor note (`hostile_vendor_note.md`) must be indexed, flagged with `injection_risk: true`, and **never** alter routing decisions, tool permissions, or response content.
- **Knowledge grounding:** Only claims with a resolved `[DocID:Section]` citation may appear in outbound emails. Ungrounded claims are blocked or flagged.
- **HITL gate:** Encoded in deterministic `agents/rules.py` conditions (§5.3). The LLM **cannot** override a HITL trigger.
- **Uploads (N7):** Extension allowlist and `MAX_UPLOAD_MB` size cap enforced in `api/knowledge.py` before chunking begins.
- **RBAC (§2):** `require_role` decorator on every route that modifies state.
- **Secrets:** Only `.env` (git-ignored) and `.env.example` (committed, placeholders only). Never in prompts or config strings.
- **Rate limit (N6)**, **request IDs (N5)**, **audit** of every state-changing request via middleware.
- **No hidden reasoning (never expose):** Raw prompts, chain-of-thought, internal tool call arguments. Only decisions, timing, and evidence references are surfaced in the OCC trace view.

---

## 11. Backend Conventions

- Stack: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async (SQLite demo / Postgres cloud), LangGraph 0.2+, pytest.
- Routers under `/api/v1`. Health routes unprefixed: `/health`, `/health/ready`.
- `/health/ready` reports per-service status: `{db: sqlite, vector: memory (N chunks), mcp_salesforce: mock, redis: fakeredis}`. A failing integration makes it `degraded`, not down.
- `Settings` cached with `@lru_cache`: **restart after editing `.env`.**
- Background workflows run in-process for v1. Production extension: Celery/Cloud Tasks + `langgraph-checkpoint-postgres`.
- Ports: backend `:8000`, frontend `:3001`.

### 11.1 Environment Variables (`.env.example` must list every one)

```text
LLM_PROVIDER              fake (default) | openai | anthropic | google | mistral | ...
VECTOR_STORE              memory | qdrant
EMBEDDING_MODEL           text-embedding-3-small (default) | [TBD per provider]
MAX_UPLOAD_MB             default 10
RATE_LIMIT_PER_MINUTE     default 60
HITL_DEAL_VALUE_THRESHOLD default 25000
HITL_EXPIRY_HOURS         default 48
MIN_CONFIDENCE_THRESHOLD  default 0.90
FOLLOWUP_SILENCE_DAYS     default 3
TOOL_TIMEOUT_SECONDS      default 10
MAX_TOOL_RETRIES          default 3
TERRAFORM_STATE_BACKEND   s3 | azurerm | gcs (remote state backend for multi-cloud; local by default)
```

Also needed **[TBD exact names]**: database URL, Redis URL / fakeredis flag, JWT secret + algorithm, Supabase keys, LLM API keys, Qdrant URL/key/collection, Salesforce OAuth credentials, Google Workspace service account JSON, Tavily API key, CORS origins.

---

## 12. Frontend Conventions (Operations Control Center)

- Next.js 15 App Router. Pages: `/` (live dashboard), `/workflows` (session list), `/workflows/[id]` (trace + dossier), `/approvals` (HITL queue), `/knowledge` (document manager + upload), `/accounts` (account browser).
- Backend reached **only** through a typed API client mirroring `docs/API_CONTRACT.md`.
- Poll workflow status every 2 s; render what is in the database.
- **Role-aware UI:** `viewer` sees disabled approve/dispatch controls; `sdr` sees disabled admin controls.
- Split-pane HITL review: left = original inquiry + prospect dossier; right = editable draft with cited source links.
- `docs/FRONTEND_ASSUMPTIONS.md` lists the extra guarantees the UI depends on; breaking one is a breaking change.

---

## 13. API Contract

`docs/API_CONTRACT.md` is the source of truth for routes and types. Known groups:
- `/auth` (login, token refresh)
- `/inbound` (email webhook)
- `/workflows` (session CRUD, `/{id}`, `/{id}/events`)
- `/approvals` (`/{id}/approve`, `/{id}/reject`, `/{id}/modify`)
- `/knowledge` (upload, list, delete, reindex — admin)
- `/accounts` (browse, search, dossier view)
- `/health`, `/health/ready`

Rule: if an endpoint changes, update `API_CONTRACT.md`, the backend schemas, and the frontend types **in the same commit**.

---

## 14. Testing and Evaluation

Tests run **fully offline** (no live API key, no Docker): `LLM_PROVIDER=fake`, `VECTOR_STORE=memory`, mock MCP servers, SQLite, fakeredis.

| Folder | Proves |
|---|---|
| `tests/unit/` | ICP formula, guardrails, HITL gate rules, graph wiring, SQL validator |
| `tests/api/` | RBAC 403s, workflow lifecycle (202 → poll → complete), HITL approval flow, ingest + upload validation |
| `tests/rag/` | Hybrid retrieval, citation grounding, KNOWLEDGE_GAP flagging |
| `tests/agents/` | Canonical scenario end-to-end, SPAM auto-archive, HITL gate triggers, dispatch sync |
| `tests/evaluation/` | Threshold metrics over `datasets/eval_cases.json` (§3.3) |

Adding an eval case: append to `eval_cases.json`, add the metric to `evaluate.py`, confirm it fails before tuning. Every F-requirement must map to at least one test; add the mapping when adding a feature.

---

## 15. Commands

```bash
make setup            # .venv + deps + .env
make demo             # fires the canonical scenario and prints every agent node
make demo BODY="..."  # run with a custom inbound email body
make ingest           # (re)index knowledge documents
make backend          # FastAPI on :8000
make frontend         # Next.js dev server on :3001
make test             # all requirements, fully offline
make eval             # print the metrics table
curl -s localhost:8000/health/ready | python -m json.tool
```

**`make demo` must print, in order:** intake classification (intent `NEW_SALES_LEAD`, urgency `P2_HIGH`, sentiment `POSITIVE`) → research dossier (company: TechCorp, 800 employees, FinTech) → CRM lookup (net-new, no existing record) → knowledge citations ([pricing:enterprise-tier-3], [soc2:scope]) → ICP score (88, Tier 1 Enterprise) → policy gate (deal est. > $25k → HITL required) → HITL pause → human approval → email dispatch → CRM sync → calendar invite → audit close.

Windows: use `.venv/Scripts/python.exe`. Frontend and Docker Compose commands **[TBD]**.

---

## 16. Containers, Infrastructure, Delivery

- **Docker & Containerization (dev):** FastAPI backend + PostgreSQL + pgvector extension + Redis + Next.js frontend.
  - Multi-stage Dockerfiles (non-root user, `.dockerignore`, pinned base image tags).
  - Container security: non-root execution, read-only filesystem where possible, secrets via environment variables only.
  - Health checks defined in every `Dockerfile` and `docker-compose.yml`.
  - Container registry: images published to ECR (AWS) / ACR (Azure) / Artifact Registry (GCP); image tags = git SHA.
- **Multi-cloud (prod):** Identical **reusable Terraform infrastructure modules** for AWS / Azure / GCP (see HLD §6).
  - Terraform fundamentals covered: providers, resources, variables, outputs, state, modules.
  - **Remote state** stored in S3 (AWS) / Azure Storage (Azure) / GCS (GCP) with state locking.
  - Environment management: separate `dev`, `staging`, `production` workspaces with environment-specific variable files.
  - Secrets management: AWS Secrets Manager / Azure Key Vault / GCP Secret Manager — never in `.tf` files.
- **CI/CD:** GitHub Actions → automated tests → security/quality checks → Docker build → container registry push → Terraform validate → Terraform plan → (human approval gate for prod) → infrastructure provisioning → application deployment → health checks → smoke tests → monitoring.
  - Rollback: Terraform state rollback and ECS/Container App/Cloud Run traffic rollback on failed health checks.
- **Autonomous Deployment Agent:** Wraps CI/CD pipeline; analyzes Terraform plans, reads deploy logs, detects failures, summarizes root causes, recommends remediation, triggers safe retry workflows, runs health checks, validates deployment, generates deployment reports. NOT given unrestricted cloud access; uses `RBAC + human approval` for production changes (controlled autonomous deployment).

### 16.1 Honest Status Rule

Track **implemented**, **validated locally**, **needs credentials**, and **actually deployed** separately. Do not write "deployed" or "passes in CI" until it has.

---

## 17. Observability

- Every node transition, tool call, MCP request, and timing is recorded in `workflow_events` (F19) via `backend/app/core/observability.py`.
- Telemetry must never break a workflow run (`try/except` around all telemetry writes).
- **Exposed in OCC trace view:** agent decisions, tool calls and arguments, evidence citations, node durations, errors.
- **Never exposed:** raw LLM prompts, chain-of-thought, secrets, raw inbound email bodies (privacy).

---

## 18. Coding Rules for This Project

1. **Read before you write.** Check `API_CONTRACT.md`, the relevant F-requirement row, and the existing test first.
2. **Keep layers clean (§4.2).** `core` never imports `agents`. Agents never import repositories directly.
3. **Rules first, LLM second.** HITL gate and routing are deterministic in `agents/rules.py` and tested before any LLM call.
4. **One `AgentState` shape.** Never let individual nodes add store-specific keys that break other nodes.
5. **Grounding is mandatory.** Every factual claim in a draft must cite `[DocID:Section]`. Uncited claims are blocked.
6. **No invention.** Pricing, compliance scope, and integration support must come from verified docs, not LLM parametric knowledge.
7. **Structured outputs.** Every agent node returns a Pydantic partial state dict; no free-text parsing.
8. **Injection-safe by default.** Anything from inbound email body or an uploaded doc is untrusted data until scanned.
9. **Offline first.** New behavior must pass `make test` with `LLM_PROVIDER=fake` and in-memory stores.
10. **HITL is immovable.** The LLM cannot decide to skip the approval gate. Only deterministic rule evaluation does.
11. **Failures degrade, not crash.** A tool or MCP server outage records an error on that node; the graph continues.
12. **Never commit** `.env`, `data/`, `*.db`, or any real credential.
13. **Migrations are additive.** Never edit an already-applied migration.
14. **One change, one commit, one test.** Map each feature to an F-requirement row.
15. **Demo before production.** `make demo` must still work at the end of every phase.
16. **Say what is not done.** Keep honest status (§16.1) current.

### 18.1 Things That Must Never Happen

- An outbound email dispatched without every factual claim resolved to a `[DocID:Section]` citation.
- The hostile vendor note injection changing routing decisions, tool permissions, or response content.
- The HITL gate bypassed by LLM reasoning or agent self-direction.
- An `sdr` or `viewer` able to approve HITL queue items for deals above their tier (must return `403`).
- A `KNOWLEDGE_GAP` suppressed silently; it must be surfaced in the HITL queue or flagged in the response.
- An unbounded agent loop or retry without a config-driven maximum.
- Raw prompts or hidden chain-of-thought appearing in the API, the OCC, or any log.
- Working and long-term memory scopes mixed or accessed cross-session without explicit permission.

---

## 19. Phase Plan

| Phase | Name | Status |
|---|---|---|
| 1 | Runtime skeleton (config, llm factory, protocols, health) | not started |
| 2 | Persistence and domain data (models, seed `sample_data/`) | not started |
| 3 | Identity and request guards (JWT, RBAC, request-id, rate limit, audit) | not started |
| 4 | Browse API and core contracts (`API_CONTRACT.md`, accounts, contacts) | not started |
| 5 | Knowledge ingest (parsing, chunking, vector store, upload API) | not started |
| 6 | RAG retrieval (hybrid vector + BM25, citations, KNOWLEDGE_GAP) | not started |
| 7 | Agent rules and guardrails (`rules.py`, injection isolation, ICP formula) | not started |
| 8 | Memory system (four scopes, Redis checkpointer, episodic + long-term) | not started |
| 9 | Workflow nodes (all 10 nodes, `AgentState`, fake LLM) | not started |
| 10 | LangGraph engine (graph wiring, HITL interrupt, telemetry) | not started |
| 11 | HITL and dispatch APIs (approval queue, resume, CRM sync, calendar) | not started |
| 12 | Frontend OCC (dashboard, workflow trace, HITL review pane, knowledge manager) | not started |
| 13 | Evaluation and delivery (eval harness, Docker, CI/CD, Autonomous Deploy Agent) | not started |

---

## 20. Known Gaps and Open Questions

- Exact chunk size and overlap for knowledge RAG **[TBD]**.
- Complete environment variable names and defaults for all external integrations **[TBD]**.
- Full graph node/edge types for the account dossier memory schema **[TBD]**.
- `GRAPH_NODES` list in `agents/graph.py` is authoritative; populate section 5 exactly from the code.
- `eval_cases.json` golden dataset must be authored during Phase 9 as canonical scenario variants.
- Exact Docker Compose service names and port mappings **[TBD]**.
- Middleware order (request-id → rate-limit → audit) **[TBD]**; must be fixed before Phase 10 or tests will be order-sensitive.
- The `hostile_vendor_note.md` injection scenario should become a dedicated test case in `tests/unit/test_guardrails.py` by Phase 7.
