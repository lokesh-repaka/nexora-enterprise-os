
# NEXORA — Task Tracker

> **The Autonomous Enterprise Operating System**
> *An intelligent workforce engineered to reason, coordinate, and execute at scale.*
>
> Architecture & Spec: [CLAUDE.md](CLAUDE.md) · BRD: [BRD_Autonomous_Business_Operations_Agent.md](BRD_Autonomous_Business_Operations_Agent.md) · PRD: [PRD_Autonomous_Business_Operations_Agent.md](PRD_Autonomous_Business_Operations_Agent.md) · FRD: [FRD_Autonomous_Business_Operations_Agent.md](FRD_Autonomous_Business_Operations_Agent.md) · HLD: [HLD_Autonomous_Business_Operations_Agent.md](HLD_Autonomous_Business_Operations_Agent.md) · LLD: [LLD_Autonomous_Business_Operations_Agent.md](LLD_Autonomous_Business_Operations_Agent.md)

**Branch convention:** `feature/<descriptive-name>` (one feature branch per sub-task; open the PR against `development`)
**Status:** `Pending ❌` · `In Progress ⏳` · `Completed ✅`

Sub-tasks in the same phase that do not share files can be branched and opened in parallel. Do not stack a branch on another feature branch. Merge the listed predecessor first when a row names one.

> **Where to start today:** Open Phase 1 — no predecessors. P1-1 through P1-4 can all be branched at once since they touch separate files (`config.py`, `main.py`, `conftest.py`, `Makefile`).

---

## Phase 1 — Runtime Skeleton (Progress: 100% — 4/4 completed)

> Depends on: nothing. Unblocks: every later phase.
> Merge order: P1-1 through P1-4 can be opened in parallel; they touch separate files.

| Task | Branch | Proves | Status |
|------|--------|--------|--------|
| P1-1 · Settings (`config.py`), JSON structured logging, and `get_llm()` / `get_embedding_model()` factory (8 providers) | `feature/backend-config-logging` | N1, N2 | Completed ✅ |
| P1-2 · FastAPI app factory, lifespan, `/health`, `/health/ready` with per-service status, and `X-Request-ID` middleware | `feature/backend-health-request-id` | N1, N5 | Completed ✅ |
| P1-3 · Offline pytest harness: `conftest.py`, fake LLM provider, in-memory vector store, fakeredis, SQLite fixture | `feature/test-harness-offline` | N1, N4 | Completed ✅ |
| P1-4 · `Makefile` targets (`setup`, `demo`, `ingest`, `backend`, `frontend`, `test`, `eval`) and `.env.example` with every variable | `feature/makefile-env-example` | N1, N4 | Completed ✅ |

---

## Phase 2 — Persistence and Domain Data (Progress: 100% — 4/4 completed)

> Depends on: P1-1. Unblocks: Phases 3, 4, 5, 7, and 8.
> Merge order: P2-1 first. P2-2 and P2-3 in parallel after it. P2-4 after P2-3.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P2-1 · SQLAlchemy 2.0 async models: `WorkflowSession`, `InboundInquiry`, `HitlApprovalQueue`, `ExecutionAuditLog`, `Account`, `Contact`, `KnowledgeDocument`, `KnowledgeChunk` | `feature/sqlalchemy-models` | P1-1 | — | Completed ✅ |
| P2-2 · DB schema migrations (Alembic or plain SQL), `schema.sql`, and Supabase RLS policies (`database/rls_policies.sql`) | `feature/db-schema-rls` | P2-1 | — | Completed ✅ |
| P2-3 · Repository layer: async CRUD for all entities; SQLAlchemy sessions never leak into agents | `feature/repository-layer` | P2-1 | — | Completed ✅ |
| P2-4 · Sample data seed: load `accounts.json`, `contacts.json`, `org_facts.json`; validate seed counts in a test | `feature/sample-data-bootstrap` | P2-3 | F5 | Completed ✅ |

---

## Phase 3 — Identity and Request Guards (Progress: 100% — 4/4 completed)

> Depends on: P1-2 and P2-1. Unblocks: protected routes in Phases 4, 11, and 12.
> Merge order: P3-1 and P3-3 in parallel. P3-2 after P3-1. P3-4 last (owns middleware order).

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P3-1 · JWT decode, `require_role` guard, and four-role RBAC model (`viewer`, `sdr`, `operator`, `admin`) | `feature/jwt-rbac-security` | P2-1 | F20 | Completed ✅ |
| P3-2 · Demo auth routes (`POST /auth/login`, `POST /auth/refresh`) and test user seed | `feature/auth-demo-tokens` | P3-1 | F20 | Completed ✅ |
| P3-3 · Redis token-bucket rate limiter middleware (`RATE_LIMIT_PER_MINUTE`) | `feature/rate-limit-redis` | P1-2 | N6 | Completed ✅ |
| P3-4 · Audit middleware (log every state-changing request) and middleware order lock | `feature/audit-middleware` | P3-1, P3-3 | N5 | Completed ✅ |

---

## Phase 4 — Browse API and Core Contracts (Progress: 100% — 3/3 completed)

> Depends on: P2-3 and P3-1. Unblocks: Phase 12 (frontend can start). Does not block Phases 5–10.
> Merge order: P4-1 first. P4-2 and P4-3 in parallel after it.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P4-1 · `docs/API_CONTRACT.md` — full route and schema specification for all API groups | `feature/api-contract-docs` | P3-1 | — | Completed ✅ |
| P4-2 · Account and contact browse endpoints (`GET /api/v1/accounts`, `/{id}`, `/contacts`) | `feature/api-browse-accounts` | P4-1 | — | Completed ✅ |
| P4-3 · Workflow session list and status endpoints (`GET /api/v1/workflows`, `/{id}`) | `feature/api-browse-workflows` | P4-1 | F1, F19 | Completed ✅ |

---

## Phase 5 — Knowledge Ingest Pipeline (Progress: 100% — 4/4 completed)

> Depends on: P2-4. Parallel with: Phases 3, 4, 7, and 8. Unblocks: Phase 6.
> Merge order: sequential pipeline — P5-1 → P5-2 → P5-3 → P5-4.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P5-1 · `VectorStoreService` protocol and `InMemory` / `Qdrant` adapters; nothing else knows which is active | `feature/rag-storage-protocols` | P2-4 | N3 | Completed ✅ |
| P5-2 · Document parser (`.md`, `.txt`, `.pdf`) and semantic chunker (configurable size/overlap) | `feature/rag-document-chunking` | P5-1 | F6 | Completed ✅ |
| P5-3 · Entity extraction from chunks; populate `knowledge_chunks` table with embeddings | `feature/rag-entity-extraction` | P5-2 | F6 | Completed ✅ |
| P5-4 · `make ingest` command and `POST /api/v1/knowledge/upload` endpoint with size + extension validation | `feature/rag-ingest-api` | P5-3 | F6, N7 | Completed ✅ |

---

## Phase 6 — RAG Retrieval and Citation Grounding (Progress: 100% — 4/4 completed)

> Depends on: P5-1. Unblocks: Phase 9. Parallel with: Phases 3, 4, 7, and 8.
> Merge order: P6-1 first (shared citation shape). P6-2 and P6-3 in parallel after it. P6-4 after P6-2.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P6-1 · `KnowledgeCitation` Pydantic schema (`doc_id`, `section`, `content`, `score`) shared by all retrieval paths | `feature/rag-citation-schema` | P5-1 | F7 | Completed ✅ |
| P6-2 · Hybrid retriever: dense vector search + BM25 sparse search + RRF fusion + reranker | `feature/rag-hybrid-retriever` | P6-1 | F6 | Completed ✅ |
| P6-3 · `KNOWLEDGE_GAP` detection: when top-k similarity < threshold, set flag and block ungrounded claims | `feature/rag-knowledge-gap-detection` | P6-2 | F7 | Completed ✅ |
| P6-4 · Knowledge document management endpoints (`GET /api/v1/knowledge`, `DELETE /{id}` — admin only) | `feature/api-knowledge-management` | P6-1, P3-1 | F20 | Completed ✅ |

---

## Phase 7 — Agent Rules, ICP Formula, and Guardrails (Progress: 100% — 4/4 completed) — PHASE COMPLETE ✅

> Depends on: P2-1. Parallel with: Phases 4, 5, 6, and 8. Unblocks: Phase 9.
> Merge order: all four branches can be open together — separate modules, no shared files.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P7-1 · `agents/rules.py`: ICP scoring formula, tier classification, HITL gate condition evaluation, territory routing | `feature/policy-routing-rules` | P2-1 | F8, F9, F10 | Completed ✅ |
| P7-2 · Guardrails injection scan: wrap all inbound email body and document content; flag `injection_risk`; test with hostile vendor note | `feature/guardrails-injection-isolation` | P2-1 | N8 | Completed ✅ |
| P7-3 · Upload content validation: extension allowlist, size cap, secret scrub before chunking | `feature/guardrails-upload-scrub` | P2-1 | N7, N8 | Completed ✅ |
| P7-4 · `backend/app/core/observability.py`: node tracer, `workflow_events` writer, `X-Trace-Id` propagation | `feature/observability-tracer` | P2-1 | F19 | Completed ✅ |

---

## Phase 8 — Memory System (Progress: 100% — 3/3 completed) — PHASE COMPLETE ✅

> Depends on: P2-3 and P3-3. Parallel with: Phases 4, 5, 6, and 7. Unblocks: Phase 9.
> Merge order: P8-1 and P8-2 in parallel. P8-3 after both.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P8-1 · Four-scope memory schemas and protocols: working (Redis), semantic (pgvector), episodic (PostgreSQL), long-term (PostgreSQL + pgvector) | `feature/memory-tier-schemas` | P2-3 | F18 | Completed ✅ |
| P8-2 · `RedisSaver` LangGraph checkpointer for working state; org facts loader from `org_facts.json` | `feature/memory-redis-checkpointer` | P3-3 | F18 | Completed ✅ |
| P8-3 · Unified `MemoryService`: `recall()`, `update_episodic()`, `update_long_term()`, `get_account_dossier()` | `feature/memory-service` | P8-1, P8-2 | F18 | Completed ✅ |

---

## Phase 9 — Workflow Agent Nodes

> Depends on: Phases 6, 7, and 8. Unblocks: Phase 10.
> Merge order: P9-1 first (shared state schema). P9-2 through P9-6 in parallel. P9-7 and P9-8 after P9-6.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P9-1 · `AgentState` TypedDict schema and fake LLM provider that returns valid structured outputs for every node | `feature/workflow-state-schemas` | P6-1, P7-1, P8-3 | N1, N2 | Completed ✅ |
| P9-2 · `intake_classify` node: parse sender, extract intent/sentiment/urgency, auto-archive SPAM | `feature/agent-node-intake` | P9-1 | F2, F3 | Completed ✅ |
| P9-3 · `research_enrichment` node: Tavily/Web MCP call, build structured dossier, cache in working memory | `feature/agent-node-research` | P9-1 | F4 | Completed ✅ |
| P9-4 · `crm_lookup` node: Salesforce MCP query by email/domain, deduplication, net-new Lead creation | `feature/agent-node-crm-lookup` | P9-1 | F5 | Completed ✅ |
| P9-5 · `knowledge_retrieval` node: hybrid RAG call, citation assembly, `KNOWLEDGE_GAP` propagation to state | `feature/agent-node-knowledge` | P9-1 | F6, F7 | Completed ✅ |
| P9-6 · `lead_qualification` node: apply ICP formula from `rules.py`, assign tier, resolve territory AE routing | `feature/agent-node-qualification` | P9-1 | F8, F9 | Completed ✅ |
| P9-7 · `response_generator` node: assemble draft body with inline citations; block ungrounded claims; compute confidence score | `feature/agent-node-response-gen` | P9-5, P9-6 | F7 | Completed ✅ |
| P9-8 · `policy_eval` node: evaluate all HITL gate conditions from `rules.py`; set `hitl_required` and `hitl_reasons` | `feature/agent-node-policy-eval` | P9-7 | F10 | Completed ✅ |
| P9-9 · `document_generate` node: Document Agent generates pre-meeting briefing packet (PDF) with prospect dossier + product highlights; store in object storage; attach URL to calendar invite | `feature/agent-node-document-gen` | P9-7 | F14 | Completed ✅ |
| P9-10 · `dispatch_sync` node: Email + Calendar + CRM agents act in concert — send email, create calendar event with video link, write CRM Lead/Activity/Stage, create follow-up task | `feature/agent-node-dispatch-sync` | P9-8, P9-9 | F12, F13, F14, F15, F16 | Completed ✅ |
| P9-11 · `followup_schedule` node: Follow-Up Agent monitors open opportunities; re-triggers outreach after `FOLLOWUP_SILENCE_DAYS`; continues workflow until closure or disqualification | `feature/agent-node-followup` | P9-10 | F16, F17 | Completed ✅ |
| P9-12 · `audit_close` node: write episodic memory record; update long-term account dossier; emit final audit log event | `feature/agent-node-audit-close` | P9-11 | F18, F19 | Completed ✅ |

---

## Phase 10 — LangGraph Workflow Engine

> Depends on: Phase 9. Unblocks: Phase 11 and Phase 12.
> Merge order: P10-1 first (graph topology). P10-2, P10-3, and P10-4 in parallel after it.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P10-1 · `agents/graph.py`: `StateGraph(AgentState)` with all 12 nodes, conditional HITL edge, `RedisSaver` checkpointer, `interrupt_before=["hitl_wait"]` | `feature/langgraph-graph-builder` | Phase 9 ✓ | F1–F20 | Completed ✅ |
| P10-2 · Node telemetry: wrap every node in `tracer.node()`; persist `workflow_events` after each transition | `feature/workflow-tracer-persistence` | P10-1 | F19 | Completed ✅ |
| P10-3 · `POST /api/v1/inbound/email` webhook + `BackgroundTask` runner + 202 session response | `feature/api-workflow-ingest` | P10-1, P3-1 | F1 | Completed ✅ |
| P10-4 · `GET /api/v1/workflows/{id}` polling endpoint and `GET /api/v1/workflows/{id}/events` SSE event stream | `feature/api-workflow-events` | P10-2, P10-3 | F1, F19 | Completed ✅ |

---

## Phase 11 — HITL Approval API and Dispatch

> Depends on: Phase 10 and P3-1. Unblocks: Phase 12 and `make demo`.
> Merge order: P11-1 and P11-2 in parallel. P11-3 after both.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P11-1 · `GET /api/v1/approvals` queue listing and `POST /api/v1/approvals/{id}/approve` + `/reject` + `/modify` endpoints; RBAC-gated to `operator`/`admin` | `feature/api-hitl-approvals` | P10-1, P3-1 | F11, F12, F20 | Completed ✅ |
| P11-2 · `hitl_wait` node: pause graph via interrupt; persist to `hitl_approval_queue`; push WebSocket/SSE event to OCC | `feature/agent-node-hitl-wait` | P10-1 | F11 | Completed ✅ |
| P11-3 · `make demo` — canonical scenario end-to-end runner that prints every node stage; validates against expected trace | `feature/cli-demo-runner` | P11-1, P11-2, P10-4 | N4 | Completed ✅ |

---

## Phase 12 — Frontend Operations Control Center

> Depends on: P4-1 and P3-2. Parallel with: Phases 5–11. Unblocks: Phase 13.
> Merge order: P12-1 and P12-2 in parallel. P12-3 after both. P12-4 after P12-3.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P12-1 · Next.js 15 App Router shell, layout, navigation, and Tailwind CSS theme | `feature/frontend-app-shell` | P4-1 | — | Completed ✅ |
| P12-2 · Typed API client mirroring every route in `docs/API_CONTRACT.md` | `feature/frontend-api-client` | P4-1 | — | Completed ✅ |
| P12-3 · Auth state, JWT handling, login page, and role-aware UI controls (disable approve for `viewer`/`sdr`) | `feature/frontend-auth-layout` | P12-1, P12-2, P3-2 | F20 | Completed ✅ |
| P12-4 · Account browser, contact dossier view, and workflow session list with status badges | `feature/frontend-browse-views` | P12-3 | — | Completed ✅ |

---

## Phase 13 — Workflow Trace, HITL Review, and Knowledge UI

> Depends on: Phase 11 and Phase 12. The only UI phase that waits on the agent graph.
> Merge order: P13-1 first. P13-2 and P13-3 in parallel. P13-4 after all three.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P13-1 · Workflow detail page (`/workflows/[id]`): live status polling, prospect dossier panel, generated draft preview | `feature/frontend-workflow-detail` | Phase 11 ✓, Phase 12 ✓ | F1, F19 | Completed ✅ |
| P13-2 · Live event tracer: node timeline, tool call cards, citation links, timing bars | `feature/frontend-event-timeline` | P13-1 | F19 | Completed ✅ |
| P13-3 · HITL approval review pane (`/approvals`): split-pane — inquiry + dossier left / editable draft + source citations right; one-click approve / reject / modify | `feature/frontend-hitl-review` | P13-1 | F11, F12 | Completed ✅ |
| P13-4 · Knowledge document manager (`/knowledge`): upload dropzone, document list with citation counts, admin delete button | `feature/frontend-knowledge-manager` | P13-1 | F6, N7 | Completed ✅ |

---

## Phase 14 — Evaluation, Testing, and Delivery

> Depends on: Phase 10 and Phase 11. Docker and CI do not depend on the frontend.
> Merge order: P14-1 and P14-2 after Phase 10/11. P14-3 and P14-4 in parallel. P14-5 and P14-6 after P14-4.

| Task | Branch | Needs | Proves | Status |
|------|--------|-------|--------|--------|
| P14-1 · Evaluation harness over `eval_cases.json` (6 CI metric thresholds from `CLAUDE.md §3.3`) | `feature/eval-metrics-suite` | Phase 10 ✓ | §3.3 | Completed ✅ |
| P14-2 · Full offline integration test suite (`make test`): all F and N requirements, fully offline | `feature/test-suite-integration` | Phase 11 ✓ | F1–F20, N1–N10 | Completed ✅ |
| P14-3 · Backend and frontend Dockerfiles (multi-stage, non-root, .dockerignore) | `feature/docker-container-images` | P14-2 | — | Completed ✅ |
| P14-4 · Multi-service Docker Compose: FastAPI + PostgreSQL + pgvector + Redis + Next.js | `feature/docker-compose-stack` | P14-3 | — | Completed ✅ |
| P14-5 · GitHub Actions CI: test → lint → build → Docker push → Terraform plan → (manual gate) → deploy | `feature/delivery-ci-pipeline` | P14-3, P14-4 | — | Completed ✅ |
| P14-6 · Autonomous Deployment Agent: wraps CI; analyzes plan, reads deploy logs, detects failures, recommends rollback; human approval gate for prod | `feature/autonomous-deploy-agent` | P14-5 | — | Completed ✅ |

---

## Dependency Overview

```text
P1 Runtime skeleton
  └─► P2 Persistence and domain data
        ├─► P3 Identity & guards ──► P4 Browse API ──► P12 OCC shell ──────────────────┐
        │                                                                               │
        ├─► P5 Knowledge ingest ──► P6 RAG retrieval ───────────────────────────────► P9 Workflow nodes
        │                                                                               │
        ├─► P7 Rules & guardrails ──────────────────────────────────────────────────► P9 Workflow nodes
        │                                                                               │
        └─► P8 Memory system ───────────────────────────────────────────────────────► P9 Workflow nodes
                                                                                        │
                                                                              P10 LangGraph engine
                                                                                        │
                                                                              P11 HITL Approval API
                                                                                        │
                                                             P13 Trace, HITL & Knowledge UI ◄── P12 OCC shell
                                                                                        │
                                                                            P14 Evaluation & delivery
```

**Key parallel windows:**
- Phases 3, 5, 7, and 8 all start the moment Phase 2 merges.
- Phase 4 unblocks Phase 12 early so frontend work runs alongside agent development.
- Phases 6 and 8 converge at Phase 9; Phase 9 converges with Phase 12 at Phase 13.

---

## PRD Requirement Coverage

Every F-requirement and N-requirement from `CLAUDE.md §3` must be covered by at least one task before Phase 14 closes.

| Req | Description (short) | Covered by |
|-----|----------------------|------------|
| F1 | Accept inbound email, return 202 session ID | P10-3, P10-4, P13-1 |
| F2 | Parse email into intent, sentiment, urgency, domain | P9-2 |
| F3 | Auto-archive SPAM with confidence ≥ 0.95 | P7-1, P9-2 |
| F4 | Enrich prospect with external firmographics | P9-3 |
| F5 | CRM lookup; create net-new Lead if not found | P9-4 |
| F6 | Hybrid vector + BM25 retrieval with citations | P5-2, P5-3, P6-2, P9-5 |
| F7 | Every factual claim cites `[DocID:Section]`; ungrounded claims blocked | P6-1, P6-3, P9-7 |
| F8 | Qualify lead via ICP formula; assign tier | P7-1, P9-6 |
| F9 | Route qualified leads to territory AE | P7-1, P9-6 |
| F10 | Evaluate all HITL gate conditions (deal value, discount, sentiment, confidence, gap) | P7-1, P9-8 |
| F11 | Persist pending draft in HITL queue; expose in OCC | P11-1, P11-2, P13-3 |
| F12 | On human approval, resume graph from checkpoint and dispatch | P10-1, P11-1, P11-2 |
| F13 | Negotiate calendar availability; offer slots in prospect timezone | P9-9 |
| F14 | On confirmation, generate calendar event with video link and briefing packet | P9-9 |
| F15 | Sync all actions to CRM (lead, activity, stage, task) | P9-9 |
| F16 | Create follow-up tasks with assignee and deadline | P9-10, P9-11 |
| F17 | Re-engage stale leads after `FOLLOWUP_SILENCE_DAYS` | P9-11 |
| F18 | Persist working state, episodic history, and long-term account dossier | P8-1, P8-2, P8-3, P9-12 |
| F19 | Expose every node transition, tool call, and timing in OCC | P7-4, P10-2, P10-4, P13-2 |
| F20 | RBAC: only `operator`/`admin` can approve HITL items above tier-1 | P3-1, P11-1, P13-3 |
| N1 | Runs offline — no live key, no Docker required | P1-3, P1-4, P14-2 |
| N2 | Provider-agnostic AI via `get_llm()` | P1-1, P9-1 |
| N3 | Replaceable external integrations via protocols | P5-1 |
| N4 | Canonical scenario completes ≤ 10 s offline | P1-4, P11-3 |
| N5 | Every response carries `X-Request-ID` and `X-Trace-Id` | P1-2, P3-4 |
| N6 | Rate limiting via Redis token bucket | P3-3 |
| N7 | Uploads validated — size cap and extension allowlist | P5-4, P7-3 |
| N8 | Untrusted content (email, docs) never becomes instructions | P7-2, P7-3 |
| N9 | HITL queue items expire and auto-reject after `HITL_EXPIRY_HOURS` | P11-2 |
| N10 | End-to-end latency ≤ 180 s P95; ≤ 300 s P99 | P7-4, P10-2, P14-1 |

---

## Map to `CLAUDE.md`

| This File Phase | Phase in `CLAUDE.md §19` |
|----------------|--------------------------|
| Phase 1 | Phase 1 — Runtime skeleton |
| Phase 2 | Phase 2 — Persistence and domain data |
| Phase 3 | Phase 3 — Identity and request guards |
| Phase 4 | Phase 4 — Browse API and core contracts |
| Phase 5 | Phase 5 — Knowledge ingest |
| Phase 6 | Phase 6 — RAG retrieval and citation grounding |
| Phase 7 | Phase 7 — Agent rules, ICP formula, guardrails |
| Phase 8 | Phase 8 — Memory system |
| Phase 9 | Phase 9 — Workflow agent nodes |
| Phase 10 | Phase 10 — LangGraph workflow engine |
| Phase 11 | Phase 11 — HITL approval API and dispatch |
| Phase 12 | Phase 12 — Frontend Operations Control Center |
| Phase 13 | Phase 13 — Workflow trace, HITL review, knowledge UI |
| Phase 14 | Phase 13 — Evaluation and delivery |

---

## Progress Summary

| Phase | Name | Tasks | Done |
|-------|------|-------|------|
| 1 | Runtime skeleton | 4 | 4 ✅ (100%) |
| 2 | Persistence and domain data | 4 | 4 ✅ (100%) |
| 3 | Identity and request guards | 4 | 4 ✅ (100%) |
| 4 | Browse API and core contracts | 3 | 3 ✅ (100%) |
| 5 | Knowledge ingest pipeline | 4 | 4 ✅ (100%) |
| 6 | RAG retrieval and citation grounding | 4 | 4 ✅ (100%) |
| 7 | Agent rules, ICP formula, and guardrails | 4 | 4 ✅ (100%) |
| 8 | Memory system | 3 | 3 ✅ (100%) |
| 9 | Workflow agent nodes | 12 | 12 ✅ (100%) |
| 10 | LangGraph workflow engine | 4 | 4 ✅ (100%) |
| 11 | HITL approval API and dispatch | 3 | 3 ✅ (100%) |
| 12 | Frontend Operations Control Center | 4 | 4 ✅ (100%) |
| 13 | Workflow trace, HITL review, and knowledge UI | 4 | 4 ✅ (100%) |
| 14 | Evaluation, testing, and delivery | 6 | 6 ✅ (100%) |
| **Total** | | **63** | **63 (100%)** |
