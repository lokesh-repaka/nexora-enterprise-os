# NEXORA — Honest Memory & Architecture Status
> *The Autonomous Enterprise Operating System — An intelligent workforce engineered to reason, coordinate, and execute at scale.*

### Phase Progress
- **Phase 1 — Runtime Skeleton:** 100% (4 of 4 tasks completed: P1-1, P1-2, P1-3, P1-4)
- **Phase 2 — Persistence and Domain Data:** 100% (4 of 4 tasks completed: P2-1, P2-2, P2-3, P2-4)
- **Phase 3 — Identity and Request Guards:** 100% (4 of 4 tasks completed: P3-1, P3-2, P3-3, P3-4)
- **Phase 4 — Browse API and Core Contracts:** 100% (3 of 3 tasks completed: P4-1, P4-2, P4-3)
- **Phase 5 — Knowledge Ingest Pipeline:** 100% (4 of 4 tasks completed: P5-1, P5-2, P5-3, P5-4) — PHASE COMPLETE ✅
- **Phase 7 — Agent Rules, ICP Formula, and Guardrails:** 25.0% (1 of 4 tasks completed: P7-1)
- **Overall Platform Progress:** 24 / 44 tasks completed (~54.5%)

### Honest Status
- **Implemented:**
  - P1-1: Settings (`config.py`), JSON structured logging with PII masking (`logging.py`), and 8-provider LLM factory (`llm.py`).
  - P1-2: FastAPI app factory, lifespan, `/health`, `/health/ready` with per-service status, and `X-Request-ID` / `X-Trace-Id` middleware (`main.py`, `middleware/request_context.py`, `api/health.py`).
  - P1-3: Offline pytest harness: `conftest.py` with autouse environment overrides, `FakeChatModel`, `FakeEmbeddings`, `InMemoryVectorStore`, `fakeredis` (sync + async), SQLite in-memory async fixture, and mock MCP adapters (`tests/conftest.py`, `tests/mocks/`).
  - P1-4: Primary `Makefile` automation targets (`setup`, `demo`, `ingest`, `backend`, `frontend`, `test`, `eval`, `lint`, `format`, `clean`) and comprehensive `.env.example` covering all Settings fields with offline-safe defaults.
  - P2-1: SQLAlchemy 2.0 async domain models: `Account`, `Contact`, `WorkflowSession`, `InboundInquiry`, `HitlApprovalQueue` (strict `Decimal` monetary precision, anti-replay unique `task_id`), `ExecutionAuditLog` (append-only), `KnowledgeDocument`, `KnowledgeChunk` with SQLite/Postgres multi-dialect JSON/UUID typing and `backend.app.core.db` engine/session infrastructure.
  - P2-2: Canonical PostgreSQL 16 `database/schema.sql`, Supabase `database/rls_policies.sql` enforcing role-based security (`admin`, `operator`, `sdr`, `viewer`) and append-only audit logs, plus Alembic async migration suite (`database/migrations/`).
  - P2-3: Asynchronous repository layer (`backend/app/repositories/`): generic `BaseRepository[ModelT]`, `AccountRepository`, `ContactRepository`, `WorkflowSessionRepository`, `InboundInquiryRepository`, `HitlApprovalQueueRepository`, strictly append-only `ExecutionAuditLogRepository`, `KnowledgeDocumentRepository`, and `KnowledgeChunkRepository`. SQLAlchemy sessions are completely isolated within repositories and never leak into agents.
  - P2-4: Sample data seed bootstrap: `sample_data/accounts.json` (20 enterprise/mid-market accounts), `sample_data/contacts.json` (40 contacts, 2 per account with 1 primary), `sample_data/org_facts.json` (TechOps Corp facts, tiers, SLAs, and security compliance), and idempotent seeder (`database/seed.py`). Canonical prospect `techcorp.com` strictly isolated as net-new.
  - P3-1: JWT authentication and 4-role RBAC security module (`backend/app/core/security.py`): direct bcrypt password hashing, cryptographically signed JWT access and refresh token lifecycle, `get_current_user` FastAPI dependency, role hierarchy matrix (`admin` > `operator`/`sdr` > `viewer`), and deterministic `require_role` route guards. Proves F20 approval gate isolation (operator/admin can approve, SDR gets 403 Forbidden).
  - P3-2: Demo auth routes (`POST /auth/login`, `POST /auth/refresh`, `GET /auth/me` with `/api/v1/auth/` aliases) in `backend/app/api/auth.py`: JSON and `x-www-form-urlencoded` OpenAPI form support, credential validation against `DEMO_USERS`, refresh token validation, and current user identity resolution.
  - P3-3: Redis token-bucket rate limiter middleware (`RateLimitMiddleware`) and core engine (`TokenBucketRateLimiter`, `backend/app/core/redis.py`) proving N6: per-operator and per-client token buckets, replenishment fill rate ($C / 60$), HTTP 429 Too Many Requests enforcement, and standard `X-RateLimit-*` / `Retry-After` headers.
  - P3-4: Audit middleware (`AuditMiddleware`, `backend/app/middleware/audit.py`) and middleware order lock in `main.py` proving N5: logs every state-changing request (POST, PUT, PATCH, DELETE) to append-only `ExecutionAuditLog`, sanitizes sensitive credentials, and guarantees `X-Request-ID` and `X-Trace-Id` propagation even through 429 rate limit responses.
  - P4-1: Comprehensive `docs/API_CONTRACT.md` detailing full route and schema specifications across all 8 platform groups, RBAC hierarchy matrix, standard RFC error envelope, SSE events, and header contracts (unblocks frontend Phase 12).
  - P4-2: Account and contact browse endpoints (`GET /api/v1/accounts`, `/{id}`, `/{id}/contacts`, `GET /api/v1/contacts`, `/{id}`) in `backend/app/api/accounts.py` with Pydantic v2 schemas (`backend/app/schemas/account.py`), pagination, ICP tier filtering, and substring keyword search.
  - P4-3: Workflow session list and status endpoints (`GET /api/v1/workflows`, `/{id}`) in `backend/app/api/workflows.py` with Pydantic v2 schemas (`backend/app/schemas/workflow.py`), pagination, status filtering, and contract-compliant state synthesis (`lead_score`, `lead_tier`, `estimated_acv`, `requires_hitl`, `hitl_reason`, `citations`) proving F1 and F19.
  - P5-1: VectorStoreService protocol (`rag/vector_store.py`) and unified `InMemoryVectorStore` / `QdrantVectorStore` adapters proving N3 (replaceable external integrations); caller remains completely decoupled via `get_vector_store()` factory.
  - P5-2: Multi-format document parser (`rag/parser.py`, `.md`, `.txt`, `.pdf`) and section-aware semantic chunker (`rag/chunker.py`) with configurable size/overlap boundaries, natural sentence/paragraph splitting, and structured citation token generation (`[DocID:Section]`) proving F6.
  - P5-3: Named entity extraction service (`rag/entity_extractor.py`) across products, pricing tiers, compliance frameworks, SLAs, monetary amounts, and cloud infrastructure, plus knowledge chunk indexing pipeline (`rag/indexer.py`) computing 1536-dim embeddings and dual-persisting to relational `knowledge_chunks` and `VectorStoreService` with citations proving F6.
  - P5-4: Knowledge upload endpoint (`POST /api/v1/knowledge/upload`, `backend/app/api/knowledge.py`) with strict admin RBAC, 10 MB payload cap and allowlist extension validation (`.md`, `.txt`, `.pdf`) proving N7, and `make ingest` automated pipeline (`rag/ingest.py`) discovering and indexing collateral across `sample_data/` proving F6.
  - P6-1: Canonical `KnowledgeCitation` Pydantic v2 schema (`rag/citation.py`) shared across all retrieval paths with `doc_id`, `section`, `content`, `score`, auto-generated `[DocID:Section]` citations, multi-source factory adapters (`from_dict`, `from_vector_hit`, `from_document_chunk`, `from_knowledge_chunk`), and draft response grounding validation (`verify_citation_grounding`) proving F7.
  - P6-2: Hybrid retriever combining dense vector search, sparse BM25 (`BM25Index`), Reciprocal Rank Fusion (`reciprocal_rank_fusion` with $k=60$), deterministic cross-encoder / overlap reranker (`score_rerank`), and `HybridRetriever` orchestrator returning ranked `list[KnowledgeCitation]` proving F6.
  - P6-3: `KNOWLEDGE_GAP` detection when retrieval fails or confidence falls below threshold (`RetrievalResult`, `retrieve_with_gap_check`) and claim blocking (`detect_and_block_ungrounded_claims`) preventing hallucinated claims and gating HITL governance (F7).
  - P6-4: Knowledge document management endpoints (`GET /api/v1/knowledge`, `DELETE /api/v1/knowledge/{id}`) in `backend/app/api/knowledge.py` with strict admin RBAC, pagination, search filtering, cascading chunk deletions, and vector store item purge proving F20.
  - P7-1: Deterministic policy and ICP qualification engine (`agents/rules.py`): pure Python ICP scoring formula ($S = 0.35 C_{size} + 0.25 C_{role} + 0.25 C_{need} + 0.15 C_{domain}$), tier classification (`TIER_1_ENTERPRISE`, `TIER_2_MIDMARKET`, `TIER_3_SELFSERVE`, `UNQUALIFIED`), territory AE assignment routing, and immutable HITL gate policy evaluation proving F8, F9, and F10.
  - P7-2: Prompt injection isolation and guardrails scanner (`backend/app/core/guardrails.py`): XML isolation container wrapping (`<untrusted_inbound_data>`), container breakout neutralization, heuristic injection scanner, canonical regression test with `sample_data/hostile_vendor_note.md` flagged with `injection_risk: true` (CRITICAL), and deterministic rule immunity validation proving N8.
- **Validated Locally:**
  - 259 unit and API integration tests passing with 100% statement coverage on guardrails and 92% overall coverage (`pytest tests/`).
  - Linters clean (`ruff check`, `ruff format --check`, `mypy` with 0 issues).
- **Needs Credentials:**
  - Live LLM providers (`openai`, `anthropic`, `google`, `azure`, `mistral`, `groq`, `ollama`) need respective API keys for live cloud execution; default `LLM_PROVIDER=fake` runs 100% offline.
- **Actually Deployed:**
  - None yet (local development phase).
- **Next Task:**
  - Phase 7 Task P7-3: Upload content validation: extension allowlist, size cap, secret scrub before chunking on branch `feature/guardrails-upload-scrub`.
