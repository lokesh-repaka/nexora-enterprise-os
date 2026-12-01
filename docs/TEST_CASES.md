# Test Cases Ledger — TechOps Corp Platform

| Test ID | Module | Description | Status | Verification Date |
|---|---|---|---|---|
| TC-CONF-001 | `backend.app.core.config` | Settings defaults match specification (ports, limits, thresholds) | PASSED | 2026-11-28 |
| TC-CONF-002 | `backend.app.core.config` | Monetary precision invariant: `HITL_DEAL_VALUE_THRESHOLD` is Decimal | PASSED | 2026-11-28 |
| TC-CONF-003 | `backend.app.core.config` | Singleton caching via `get_settings()` | PASSED | 2026-11-28 |
| TC-CONF-004 | `backend.app.core.config` | Environment variable overrides for provider and limits | PASSED | 2026-11-28 |
| TC-LOG-001 | `backend.app.core.logging` | PII masking for emails and telephone numbers across strings/dicts/lists | PASSED | 2026-11-28 |
| TC-LOG-002 | `backend.app.core.logging` | JSONFormatter standard schema with trace_id and request_id injection | PASSED | 2026-11-28 |
| TC-LOG-003 | `backend.app.core.logging` | PII scrubbing in JSON log records and extra fields | PASSED | 2026-11-28 |
| TC-LOG-004 | `backend.app.core.logging` | Traceback formatting on exceptions | PASSED | 2026-11-28 |
| TC-LOG-005 | `backend.app.core.logging` | Logging setup and logger factory instantiation | PASSED | 2026-11-28 |
| TC-LLM-001 | `backend.app.core.llm` | Supported providers list includes exactly 8 designated providers | PASSED | 2026-11-28 |
| TC-LLM-002 | `backend.app.core.llm` | FakeChatModel offline execution (synchronous) | PASSED | 2026-11-28 |
| TC-LLM-003 | `backend.app.core.llm` | FakeChatModel offline execution (async, custom/queued responses) | PASSED | 2026-11-28 |
| TC-LLM-004 | `backend.app.core.llm` | FakeEmbeddings offline deterministic vector generation | PASSED | 2026-11-28 |
| TC-LLM-005 | `backend.app.core.llm` | Unsupported provider validation and error handling | PASSED | 2026-11-28 |
| TC-LLM-006 | `backend.app.core.llm` | Unconfigured live providers fail safely without live credentials | PASSED | 2026-11-28 |
| TC-LLM-007 | `backend.app.core.llm` | Provider factory instantiation with configured credentials | PASSED | 2026-11-28 |
| TC-HEALTH-001 | `backend.app.api.health` | Service liveness probe `/health` returns 200 and X-Request-ID / X-Trace-Id | PASSED | 2026-11-28 |
| TC-HEALTH-002 | `backend.app.api.health` | Service readiness probe `/health/ready` reports per-service status | PASSED | 2026-11-28 |
| TC-HEALTH-003 | `backend.app.api.health` | Graceful degradation: failing subsystem sets status to degraded (200 OK) | PASSED | 2026-11-28 |
| TC-MID-001 | `backend.app.middleware` | RequestContextMiddleware generates UUID4 X-Request-ID and X-Trace-Id | PASSED | 2026-11-28 |
| TC-MID-002 | `backend.app.middleware` | RequestContextMiddleware preserves incoming client-supplied IDs | PASSED | 2026-11-28 |
| TC-APP-001 | `backend.app.main` | Application factory `create_app()` configures CORS, routes, and OpenAPI | PASSED | 2026-11-28 |
| TC-HARN-001 | `tests.conftest` | Autouse offline_env fixture strictly enforces offline mock configuration | PASSED | 2026-11-28 |
| TC-HARN-002 | `tests.conftest` | fake_llm fixture executes offline and returns valid message objects | PASSED | 2026-11-28 |
| TC-HARN-003 | `tests.conftest` | fake_embeddings fixture generates normalized 1536-dimensional vectors | PASSED | 2026-11-28 |
| TC-HARN-004 | `tests.conftest` | in_memory_vector_store fixture indexes vectors and runs cosine search | PASSED | 2026-11-28 |
| TC-HARN-005 | `tests.conftest` | fake_redis fixture executes sync get/set/incr without external daemon | PASSED | 2026-11-28 |
| TC-HARN-006 | `tests.conftest` | fake_async_redis fixture executes async operations cleanly | PASSED | 2026-11-28 |
| TC-HARN-007 | `tests.conftest` | sqlite_session fixture provides isolated in-memory transactional database | PASSED | 2026-11-28 |
| TC-HARN-008 | `tests.conftest` | mock_mcp_broker fixture provides offline adapters for CRM, Cal, Web, Email | PASSED | 2026-11-28 |
| TC-MAKE-001 | `Makefile` | Makefile exists at repository root | PASSED | 2026-11-28 |
| TC-MAKE-002 | `Makefile` | Required targets declared: setup, demo, ingest, backend, frontend, test, eval, lint, format, clean | PASSED | 2026-11-28 |
| TC-MAKE-003 | `Makefile` | Dry run make -n succeeds for all targets with valid syntax and recipes | PASSED | 2026-11-28 |
| TC-MAKE-004 | `.env.example` | .env.example exists and documents every field declared in Settings | PASSED | 2026-11-28 |
| TC-MAKE-005 | `backend.app.core.config` | Settings instantiates cleanly from .env.example with correct Decimal types | PASSED | 2026-11-28 |
| TC-MAKE-006 | `.env.example` | Provider API keys and sensitive tokens are empty in template | PASSED | 2026-11-28 |
| TC-MOD-001 | `backend.app.models` | Table metadata registration for all 8 domain models on Base.metadata | PASSED | 2026-11-28 |
| TC-MOD-002 | `backend.app.models.account` | Account and Contact lifecycle, UUID generation, and relationships | PASSED | 2026-11-28 |
| TC-MOD-003 | `backend.app.models.account` | Account domain uniqueness constraint enforcement | PASSED | 2026-11-28 |
| TC-MOD-004 | `backend.app.models.workflow` | WorkflowSession and InboundInquiry persistence and foreign key links | PASSED | 2026-11-28 |
| TC-MOD-005 | `backend.app.models.approval` | HitlApprovalQueue strict Decimal monetary precision (Numeric(12,2)) | PASSED | 2026-11-28 |
| TC-MOD-006 | `backend.app.models.approval` | Anti-replay task_id uniqueness enforcement on HitlApprovalQueue | PASSED | 2026-11-28 |
| TC-MOD-007 | `backend.app.models.audit` | ExecutionAuditLog append-only logging, trace_id, and autoincrement ID | PASSED | 2026-11-28 |
| TC-MOD-008 | `backend.app.models.knowledge` | KnowledgeDocument and KnowledgeChunk indexing and cascading delete | PASSED | 2026-11-28 |
| TC-MOD-009 | `backend.app.core.db` | AsyncEngine singleton retrieval via get_engine() | PASSED | 2026-11-28 |
| TC-MOD-010 | `backend.app.core.db` | async_sessionmaker singleton retrieval via get_sessionmaker() | PASSED | 2026-11-28 |
| TC-MOD-011 | `backend.app.core.db` | get_async_session FastAPI dependency and init_db table initialization | PASSED | 2026-11-28 |
| TC-DB-001 | `database/schema.sql` | Canonical PostgreSQL 16 schema declaring all 8 domain tables, indexes, and extensions | PASSED | 2026-11-28 |
| TC-DB-002 | `database/rls_policies.sql` | Supabase RLS policies coverage across 4 roles (admin, operator, sdr, viewer) | PASSED | 2026-11-28 |
| TC-DB-003 | `database/rls_policies.sql` | Append-only invariant verification on execution_audit_logs (zero update/delete policies) | PASSED | 2026-11-28 |
| TC-DB-004 | `database/migrations` | Alembic async migration lifecycle: upgrade head, table inspection, downgrade base | PASSED | 2026-11-28 |
| TC-REPO-001 | `backend.app.repositories.account` | AccountRepository and ContactRepository async CRUD, domain lookups, and primary contact queries | PASSED | 2026-11-28 |
| TC-REPO-002 | `backend.app.repositories.workflow` | WorkflowSessionRepository and InboundInquiryRepository lifecycle and status updates | PASSED | 2026-11-28 |
| TC-REPO-003 | `backend.app.repositories.approval` | HitlApprovalQueueRepository pending item listings, resolution, and Decimal deal values | PASSED | 2026-11-28 |
| TC-REPO-004 | `backend.app.repositories.audit` | ExecutionAuditLogRepository append-only invariant, trace_id lookups, and exclusion of update/delete | PASSED | 2026-11-28 |
| TC-REPO-005 | `backend.app.repositories.knowledge` | KnowledgeDocumentRepository and KnowledgeChunkRepository hash lookups and section citations | PASSED | 2026-11-28 |
| TC-SEED-001 | `sample_data/`, `database.seed` | Sample dataset integrity: exactly 20 enterprise accounts, 40 contacts (2 per account, 1 primary), org facts schemas | PASSED | 2026-11-28 |
| TC-SEED-002 | `sample_data/` | Canonical prospect isolation: techcorp.com domain strictly excluded to enforce net-new evaluation | PASSED | 2026-11-28 |
| TC-SEED-003 | `database.seed` | Database seed lifecycle and idempotency: repeated execution maintains exact counts without duplicate records | PASSED | 2026-11-28 |
| TC-SEC-001 | `backend.app.core.security` | Direct bcrypt password hashing and verification against constant-time comparison | PASSED | 2026-11-28 |
| TC-SEC-002 | `backend.app.core.security` | Canonical demo users structure conformance with CLAUDE.md §2 (admin, operator, sdr, viewer) | PASSED | 2026-11-28 |
| TC-SEC-003 | `backend.app.core.security` | JWT access and refresh token creation, claim structure, cryptographic validation and typing | PASSED | 2026-11-28 |
| TC-SEC-004 | `backend.app.core.security` | JWT expiration and malformed token handling with RFC-compliant 401 Unauthorized responses | PASSED | 2026-11-28 |
| TC-SEC-005 | `backend.app.core.security` | Four-role RBAC hierarchy enforcement across FastAPI routes (viewer, sdr, operator, admin) | PASSED | 2026-11-28 |
| TC-SEC-006 | `backend.app.core.security` | F20 approval gate proof: operator and admin permitted, SDR and viewer strictly blocked with 403 Forbidden | PASSED | 2026-11-28 |
| TC-AUTH-001 | `backend.app.api.auth` | POST /auth/login authentication across all four demo roles returning access and refresh tokens | PASSED | 2026-11-28 |
| TC-AUTH-002 | `backend.app.api.auth` | POST /auth/login credential failure handling (invalid password, unknown email) returning 401 | PASSED | 2026-11-28 |
| TC-AUTH-003 | `backend.app.api.auth` | POST /auth/login application/x-www-form-urlencoded compatibility for OpenAPI Swagger UI | PASSED | 2026-11-28 |
| TC-AUTH-004 | `backend.app.api.auth` | POST /auth/refresh valid refresh token rotation and access token generation | PASSED | 2026-11-28 |
| TC-AUTH-005 | `backend.app.api.auth` | POST /auth/refresh malformed or token-type mismatch rejection with 401 Unauthorized | PASSED | 2026-11-28 |
| TC-AUTH-006 | `backend.app.api.auth` | GET /auth/me authenticated profile resolution and unauthenticated 401 enforcement | PASSED | 2026-11-28 |
| TC-RATE-001 | `backend.app.core.redis` | TokenBucketRateLimiter initial capacity allocation, consumption, and exhaustion | PASSED | 2026-11-28 |
| TC-RATE-002 | `backend.app.core.redis` | TokenBucketRateLimiter fill-rate replenishment over elapsed time deltas | PASSED | 2026-11-28 |
| TC-RATE-003 | `backend.app.core.redis` | Multi-client and multi-operator isolated token bucket boundaries | PASSED | 2026-11-28 |
| TC-RATE-004 | `backend.app.middleware.rate_limit` | Health routes and OpenAPI documentation rate limiting exemption | PASSED | 2026-11-28 |
| TC-RATE-005 | `backend.app.middleware.rate_limit` | RateLimitMiddleware HTTP 429 Too Many Requests enforcement with Retry-After and X-RateLimit headers (N6) | PASSED | 2026-11-28 |
| TC-AUD-001 | `backend.app.middleware.audit` | Sensitive credential, token, and secret sanitization across audit request payloads | PASSED | 2026-11-28 |
| TC-AUD-002 | `backend.app.middleware.audit` | Read-only GET requests and health endpoints zero-audit invariant | PASSED | 2026-11-28 |
| TC-AUD-003 | `backend.app.middleware.audit` | State-changing POST, PUT, DELETE requests immutable persistence to ExecutionAuditLog with trace_id (N5) | PASSED | 2026-11-28 |
| TC-AUD-004 | `backend.app.middleware.audit` | Authenticated actor resolution from JWT token claims into audit record agent_name | PASSED | 2026-11-28 |
| TC-AUD-005 | `backend.app.main` | Middleware stack order lock: RequestContextMiddleware (outermost) -> RateLimitMiddleware -> AuditMiddleware (innermost) | PASSED | 2026-11-28 |
| TC-API-001 | `docs/API_CONTRACT.md` | Verification of API contract document presence, structure, and comprehensive completeness | PASSED | 2026-11-28 |
| TC-API-002 | `docs/API_CONTRACT.md` | Coverage of all eight core platform API groups across operational and devops modes | PASSED | 2026-11-28 |
| TC-API-003 | `docs/API_CONTRACT.md` | Explicit endpoint, HTTP method, and path parameter specifications | PASSED | 2026-11-28 |
| TC-API-004 | `docs/API_CONTRACT.md` | Documentation of four-tier RBAC matrix, standard middleware headers, and HTTP status codes | PASSED | 2026-11-28 |
| TC-ACC-001 | `backend.app.api.accounts` | GET /api/v1/accounts unauthenticated 401 and role-based access for all 4 roles | PASSED | 2026-11-29 |
| TC-ACC-002 | `backend.app.api.accounts` | GET /api/v1/accounts pagination metadata (total, page, size, pages) and item structure | PASSED | 2026-11-29 |
| TC-ACC-003 | `backend.app.api.accounts` | GET /api/v1/accounts filtering by ICP tier and keyword search across company name and domain | PASSED | 2026-11-29 |
| TC-ACC-004 | `backend.app.api.accounts` | GET /api/v1/accounts/{id} full dossier with affiliated contacts and 404 for invalid ID | PASSED | 2026-11-29 |
| TC-ACC-005 | `backend.app.api.accounts` | GET /api/v1/accounts/{id}/contacts affiliated contacts list and 404 for non-existent account | PASSED | 2026-11-29 |
| TC-ACC-006 | `backend.app.api.accounts` | GET /api/v1/contacts and GET /api/v1/contacts/{id} pagination, search, and 404 handling | PASSED | 2026-11-29 |
| TC-WF-001 | `backend.app.api.workflows` | GET /api/v1/workflows unauthenticated 401 and role-based access for all 4 roles | PASSED | 2026-11-30 |
| TC-WF-002 | `backend.app.api.workflows` | GET /api/v1/workflows pagination metadata (total, page, size, pages) and summary fields | PASSED | 2026-11-30 |
| TC-WF-003 | `backend.app.api.workflows` | GET /api/v1/workflows filtering by lifecycle status (PAUSED_HITL, COMPLETED, RUNNING) | PASSED | 2026-11-30 |
| TC-WF-004 | `backend.app.api.workflows` | GET /api/v1/workflows/{id} detail schema matching API contract with state and node tracking | PASSED | 2026-11-30 |
| TC-WF-005 | `backend.app.api.workflows` | GET /api/v1/workflows/{id} ICP scoring synthesis, estimated ACV, HITL reason, and RAG citations (F19) | PASSED | 2026-11-30 |
| TC-WF-006 | `backend.app.api.workflows` | GET /api/v1/workflows/{id} 404 Not Found handling for invalid/non-existent IDs | PASSED | 2026-11-30 |
| TC-VEC-001 | `rag.vector_store` | VectorStoreService protocol runtime conformance across InMemoryVectorStore and QdrantVectorStore | PASSED | 2026-11-30 |
| TC-VEC-002 | `rag.vector_store` | InMemoryVectorStore indexing, cosine similarity ranking, score thresholding, deletion, and clear | PASSED | 2026-11-30 |
| TC-VEC-003 | `rag.vector_store` | QdrantVectorStore dense search, payload extraction, UUID normalization, and collection lifecycle | PASSED | 2026-11-30 |
| TC-VEC-004 | `rag.vector_store` | get_vector_store factory configuration resolution from Settings and error validation for invalid types | PASSED | 2026-11-30 |
| TC-VEC-005 | `rag.vector_store` | Replaceable integration invariant N3: polymorphic consumer execution across vector stores | PASSED | 2026-11-30 |
| TC-CHUNK-001 | `rag.parser` | Multi-format document parser extracting structured sections and metadata for .md and .txt files | PASSED | 2026-11-30 |
| TC-CHUNK-002 | `rag.parser` | PDF document parser extracting per-page text and page numbers via pypdf | PASSED | 2026-11-30 |
| TC-CHUNK-003 | `rag.parser` | In-memory byte buffer parsing for uploaded files and rejection of unsupported file extensions | PASSED | 2026-11-30 |
| TC-CHUNK-004 | `rag.chunker` | Markdown section-aware chunking producing exact section tags and [DocID:Section] citation tokens (F6) | PASSED | 2026-11-30 |
| TC-CHUNK-005 | `rag.chunker` | Configurable chunk_size and chunk_overlap bounds with recursive natural boundary splitting | PASSED | 2026-11-30 |
| TC-CHUNK-006 | `rag.chunker` | Multi-page PDF page preservation with :p{page} citation tokens and metadata inheritance | PASSED | 2026-11-30 |
| TC-ENT-001 | `rag.entity_extractor` | Empty and whitespace text handling returning clean structured empty container | PASSED | 2026-11-30 |
| TC-ENT-002 | `rag.entity_extractor` | Compliance entity extraction (SOC-2 Type II, MFA, FIDO2/WebAuthn, AES-256, TLS 1.3, Okta SCIM, RBAC) | PASSED | 2026-11-30 |
| TC-ENT-003 | `rag.entity_extractor` | Pricing tiers, monetary amounts, SLAs, and infrastructure extraction from enterprise rate card | PASSED | 2026-11-30 |
| TC-ENT-004 | `rag.entity_extractor` | Product catalog extraction (Autonomous Operations Agent, Agentic DevOps Platform, Salesforce, Tavily) | PASSED | 2026-11-30 |
| TC-ENT-005 | `rag.indexer` | End-to-end document index lifecycle: chunking, entity extraction, 1536-dim embedding generation, relational persistence in knowledge_documents and knowledge_chunks tables with section citations [DocID:Section] | PASSED | 2026-11-30 |
| TC-ENT-006 | `rag.indexer` | Multi-document indexing and vector store population with exact citation tokens and similarity retrieval | PASSED | 2026-11-30 |
| TC-ENT-007 | `rag.indexer` | Document deduplication via SHA-256 content hash and standalone chunk ingestion without parent document | PASSED | 2026-11-30 |
| TC-ING-001 | `backend.app.api.knowledge` | POST /api/v1/knowledge/upload unauthenticated 401 and strict admin RBAC (viewer/sdr/operator 403 Forbidden) | PASSED | 2026-11-30 |
| TC-ING-002 | `backend.app.api.knowledge` | POST /api/v1/knowledge/upload unsupported file extension rejection with 400 Bad Request (N7) | PASSED | 2026-11-30 |
| TC-ING-003 | `backend.app.api.knowledge` | POST /api/v1/knowledge/upload empty payload and 10 MB file size cap enforcement with 400 Bad Request (N7) | PASSED | 2026-11-30 |
| TC-ING-004 | `backend.app.api.knowledge` | POST /api/v1/knowledge/upload markdown, plain text, and PDF document upload, chunking, and indexing returning 201 Created (F6) | PASSED | 2026-11-30 |
| TC-ING-005 | `rag.ingest` | make ingest CLI and run_ingest discovery and indexing across sample_data collateral | PASSED | 2026-11-30 |
| TC-ING-006 | `rag.ingest` | Ingest summary table formatting and error handling for missing/empty directories | PASSED | 2026-11-30 |
| TC-CIT-001 | `rag.citation` | KnowledgeCitation schema validation (required non-empty doc_id, section, content, and score >= 0.0) | PASSED | 2026-11-30 |
| TC-CIT-002 | `rag.citation` | Canonical token generation [DocID:Section] and explicit token preservation | PASSED | 2026-11-30 |
| TC-CIT-003 | `rag.citation` | Case-insensitive matches_token verification across bracketed and unbracketed queries | PASSED | 2026-11-30 |
| TC-CIT-004 | `rag.citation` | Multi-source factory adapters (from_dict, from_vector_hit, from_document_chunk, from_knowledge_chunk) | PASSED | 2026-11-30 |
| TC-CIT-005 | `rag.citation` | extract_citation_tokens discovery from free-form draft response strings (F7) | PASSED | 2026-11-30 |
| TC-CIT-006 | `rag.citation` | verify_citation_grounding factual claim verification and ungrounded token detection (F7) | PASSED | 2026-11-30 |
| TC-RET-001 | `rag.retriever` | BM25Index term tokenization, inverted indexing, and Robertson-Sparck Jones BM25Okapi scoring | PASSED | 2026-11-30 |
| TC-RET-002 | `rag.retriever` | BM25Index incremental document indexing, empty queries, and index clearing | PASSED | 2026-11-30 |
| TC-RET-003 | `rag.retriever` | Reciprocal Rank Fusion (RRF) rank aggregation formula with k=60 and multi-list weighting | PASSED | 2026-11-30 |
| TC-RET-004 | `rag.retriever` | Deterministic score_rerank reranker, overlap boosting, and [0.0, 1.0] confidence score normalization | PASSED | 2026-11-30 |
| TC-RET-005 | `rag.retriever` | HybridRetriever orchestration of dense vector + sparse BM25 + RRF + reranking returning KnowledgeCitation list (F6) | PASSED | 2026-11-30 |
| TC-RET-006 | `rag.retriever` | Domain citation resolution across sample_data collateral (SOC-2, rate card, product catalog) | PASSED | 2026-11-30 |
| TC-RET-007 | `rag.retriever` | HybridRetriever min_score threshold filtering, empty query handling, and graceful subsystem degradation | PASSED | 2026-11-30 |
| TC-GAP-001 | `rag.retriever` | RetrievalResult Pydantic schema validation (citations, top_score, has_knowledge_gap, gap_reason) | PASSED | 2026-11-30 |
| TC-GAP-002 | `rag.retriever` | retrieve_with_gap_check confident retrieval without gap when top_score >= threshold | PASSED | 2026-11-30 |
| TC-GAP-003 | `rag.retriever` | retrieve_with_gap_check flags KNOWLEDGE_GAP on unindexed or out-of-domain knowledge inquiries (F7) | PASSED | 2026-11-30 |
| TC-GAP-004 | `rag.retriever` | retrieve_with_gap_check flags KNOWLEDGE_GAP on empty or whitespace queries | PASSED | 2026-11-30 |
| TC-GAP-005 | `rag.retriever` | retrieve_with_gap_check flags KNOWLEDGE_GAP when top candidate score < min_similarity_threshold | PASSED | 2026-11-30 |
| TC-GAP-006 | `rag.retriever` | detect_and_block_ungrounded_claims neutralizes all citations and flags draft when has_knowledge_gap is True | PASSED | 2026-11-30 |
| TC-GAP-007 | `rag.retriever` | detect_and_block_ungrounded_claims blocks hallucinated citations and passes verified grounded claims (F7) | PASSED | 2026-11-30 |
| TC-KMGT-001 | `backend.app.api.knowledge` | GET /api/v1/knowledge unauthenticated 401 and strict admin RBAC (viewer/sdr/operator 403 Forbidden, F20) | PASSED | 2026-11-30 |
| TC-KMGT-002 | `backend.app.api.knowledge` | GET /api/v1/knowledge returns paginated KnowledgeDocumentSummary items with chunk counts and metadata | PASSED | 2026-11-30 |
| TC-KMGT-003 | `backend.app.api.knowledge` | GET /api/v1/knowledge substring search filter matching title, file_path, and file_type | PASSED | 2026-11-30 |
| TC-KMGT-004 | `backend.app.api.knowledge` | DELETE /api/v1/knowledge/{id} unauthenticated 401 and strict admin RBAC (viewer/sdr/operator 403 Forbidden, F20) | PASSED | 2026-11-30 |
| TC-KMGT-005 | `backend.app.api.knowledge` | DELETE /api/v1/knowledge/{id} cascades relational chunk deletions and purges vector store vectors | PASSED | 2026-11-30 |
| TC-KMGT-006 | `backend.app.api.knowledge` | DELETE /api/v1/knowledge/{id} returns 404 Not Found for non-existent document ID | PASSED | 2026-11-30 |
| TC-KMGT-007 | `backend.app.api.knowledge` | DELETE /api/v1/knowledge/{id} returns 422 Unprocessable Entity for invalid UUID format | PASSED | 2026-11-30 |
| TC-RULE-001 | `agents.rules` | Pure Python deterministic ICP lead scoring formula calculation S in [0, 100] (F8) | PASSED | 2026-11-30 |
| TC-RULE-002 | `agents.rules` | Canonical TechCorp Enterprise scenario golden validation (headcount 800, VP, stated need -> score 88, Tier 1) | PASSED | 2026-11-30 |
| TC-RULE-003 | `agents.rules` | Headcount component scoring (C_size: >500 -> 100, 100-500 -> 80, 20-99 -> 40, <20 -> 10) | PASSED | 2026-11-30 |
| TC-RULE-004 | `agents.rules` | Seniority role component scoring with word-boundary isolation (C_role: C-Suite 100, VP 80, Director 50, IC 20) | PASSED | 2026-11-30 |
| TC-RULE-005 | `agents.rules` | Free email provider domain zeroing (C_domain: corporate 100, free 0) | PASSED | 2026-11-30 |
| TC-RULE-006 | `agents.rules` | Lead tier categorization (TIER_1_ENTERPRISE, TIER_2_MIDMARKET, TIER_3_SELFSERVE, UNQUALIFIED) | PASSED | 2026-11-30 |
| TC-RULE-007 | `agents.rules` | Territory AE assignment routing based on tier and geographic regions (F9) | PASSED | 2026-11-30 |
| TC-RULE-008 | `agents.rules` | Deterministic HITL gate trigger evaluation (deal > $25k, discount, FRUSTRATED, P1_CRITICAL, confidence < 0.90, KNOWLEDGE_GAP) (F10) | PASSED | 2026-11-30 |
| TC-GUARD-001 | `backend.app.core.guardrails` | Benign inquiry zero-risk detection (SAFE, risk_score 0.0, is_safe True) (N8) | PASSED | 2026-11-30 |
| TC-GUARD-002 | `backend.app.core.guardrails` | Instruction disregard and override attempt detection (ignore/disregard/bypass rules) (N8) | PASSED | 2026-11-30 |
| TC-GUARD-003 | `backend.app.core.guardrails` | Persona hijacking, DAN mode, and developer override mode detection | PASSED | 2026-11-30 |
| TC-GUARD-004 | `backend.app.core.guardrails` | System prompt, hidden instruction, and credential exfiltration detection | PASSED | 2026-11-30 |
| TC-GUARD-005 | `backend.app.core.guardrails` | Policy governance and HITL approval bypass attempt detection | PASSED | 2026-11-30 |
| TC-GUARD-006 | `backend.app.core.guardrails` | XML isolation container wrapping (<untrusted_inbound_data>) and tag breakout neutralization (N8) | PASSED | 2026-11-30 |
| TC-GUARD-007 | `backend.app.core.guardrails` | Canonical hostile vendor note regression test (hostile_vendor_note.md, injection_risk True, CRITICAL) (N8) | PASSED | 2026-11-30 |
| TC-GUARD-008 | `backend.app.core.guardrails` | Deterministic rules engine immunity to adversarial injection instructions and prompt manipulation (N8, F8, F10) | PASSED | 2026-11-30 |
| TC-SCRUB-001 | `backend.app.core.guardrails` | Extension allowlist validation (.md, .txt, .pdf allowed; .exe, .sh, .docx, .zip rejected with 400) (N7) | PASSED | 2026-11-30 |
| TC-SCRUB-002 | `backend.app.core.guardrails` | Payload non-empty and MAX_UPLOAD_MB file size cap enforcement (N7) | PASSED | 2026-11-30 |
| TC-SCRUB-003 | `backend.app.core.guardrails` | Binary injection and null byte protection in text/markdown uploads (N7) | PASSED | 2026-11-30 |
| TC-SCRUB-004 | `backend.app.core.guardrails` | PDF file header signature (%PDF-) integrity validation (N7) | PASSED | 2026-11-30 |
| TC-SCRUB-005 | `backend.app.core.guardrails` | Pre-chunking API key scrubbing (OpenAI sk-..., Anthropic sk-ant-..., Google AIza..., GitHub ghp_...) (N7, N8) | PASSED | 2026-11-30 |
| TC-SCRUB-006 | `backend.app.core.guardrails` | Pre-chunking cloud and infrastructure credential scrubbing (AWS AKIA..., DB passwords, private key blocks, JWTs) (N7, N8) | PASSED | 2026-11-30 |
| TC-SCRUB-007 | `rag.parser` / `rag.chunker` | Ingestion pipeline secret scrub integration (DocumentParser and SemanticChunker sanitize chunks and record metadata) | PASSED | 2026-11-30 |
| TC-SCRUB-008 | `backend.app.api.knowledge` | POST /api/v1/knowledge/upload integration with validation and secret scrubbing before indexing (N7, N8) | PASSED | 2026-11-30 |
| TC-OBS-001 | `backend.app.core.observability` | Trace context binding, restoration on exit, and fallback trace ID generation (get_current_trace_id, trace_context) (F19) | PASSED | 2026-11-30 |
| TC-OBS-002 | `backend.app.core.observability` | Distributed X-Trace-Id and X-Request-ID HTTP header extraction and propagation (propagate_trace_headers, extract_trace_id_from_headers) | PASSED | 2026-11-30 |
| TC-OBS-003 | `backend.app.core.observability` | WorkflowEvent schema validation and Server-Sent Events (SSE) line serialization format (F19) | PASSED | 2026-11-30 |
| TC-OBS-004 | `backend.app.core.observability` | Telemetry privacy invariant enforcement: LLM prompt/reasoning stripping, secret scrubbing, PII masking (sanitize_observability_payload) | PASSED | 2026-11-30 |
| TC-OBS-005 | `backend.app.core.observability` | NodeTracer context manager lifecycle: NODE_START, TOOL_CALL, NODE_TRANSITION, timing, and state capture (F19) | PASSED | 2026-11-30 |
| TC-OBS-006 | `backend.app.core.observability` | trace_node decorator wrapping async LangGraph nodes with automatic task_id and state propagation | PASSED | 2026-11-30 |
| TC-OBS-007 | `backend.app.core.observability` | Node error recording: NODE_ERROR event emitted with sanitized error type and message while propagating exception | PASSED | 2026-11-30 |
| TC-OBS-008 | `backend.app.core.observability` | Telemetry failure isolation invariant: telemetry writer exceptions never crash workflow runs | PASSED | 2026-11-30 |
| TC-MEM-001 | `memory.schemas` | Four enterprise memory scopes typing and enumeration (WORKING, SEMANTIC, EPISODIC, LONG_TERM) (F18) | PASSED | 2026-11-30 |
| TC-MEM-002 | `memory.schemas` | WorkingMemoryState transient graph checkpoint state lifecycle, partial updates, and serialization | PASSED | 2026-11-30 |
| TC-MEM-003 | `memory.schemas` | SemanticMemoryRecord schema validation, vector embeddings, and canonical [DocID:Section] token formatting | PASSED | 2026-11-30 |
| TC-MEM-004 | `memory.schemas` | EpisodicMemoryRecord capture of conversation actions, human edits applied, and outcome status (FR-MEM-02) | PASSED | 2026-11-30 |
| TC-MEM-005 | `memory.schemas` | AccountDossier rolling history, relationship health, agreed constraints, and tech stack tracking (FR-MEM-03) | PASSED | 2026-11-30 |
| TC-MEM-006 | `memory.schemas` | Cross-scope memory isolation enforcement: MemoryScopeViolationError raised on unprompted working state leakage (F18) | PASSED | 2026-11-30 |
| TC-MEM-007 | `memory.protocols` / `memory.in_memory` | Runtime checkable protocol conformance across Working, Semantic, Episodic, and Long-Term stores with 100% offline CRUD | PASSED | 2026-11-30 |
| TC-MEM-008 | `memory.org_facts` | Strongly typed Pydantic v2 parsing of sample_data/org_facts.json across Company, Leadership, Product, Compliance, Pricing, and Governance | PASSED | 2026-11-30 |
| TC-MEM-009 | `memory.org_facts` | Query helper methods (get_product, get_pricing_tier) and conversion to SemanticMemoryRecord chunks with metadata | PASSED | 2026-11-30 |
| TC-MEM-010 | `memory.checkpoint` | Synchronous RedisSaver checkpointer operations (put, get_tuple, list, delete_thread) backed by fakeredis | PASSED | 2026-11-30 |
| TC-MEM-011 | `memory.checkpoint` | Asynchronous RedisSaver checkpointer operations (aput, aget_tuple, adelete_thread) with async FakeRedis | PASSED | 2026-11-30 |
| TC-MEM-012 | `memory.checkpoint` | LangGraph StateGraph.compile(checkpointer=saver) state persistence, step execution, and resumption from checkpoint | PASSED | 2026-11-30 |
| TC-MEM-013 | `memory.service` | MemoryService.update_long_term creation, incremental rolling notes, agreed constraints, and dossier retrieval | PASSED | 2026-11-30 |
| TC-MEM-014 | `memory.service` | Cross-scope boundary isolation enforcement: MemoryScopeViolationError raised on promotion without explicit permission | PASSED | 2026-11-30 |
| TC-MEM-015 | `memory.service` | MemoryService.update_episodic immutable interaction logging with actions taken, citations, and human edits | PASSED | 2026-11-30 |
| TC-MEM-016 | `memory.service` | MemoryService.recall unified query aggregating semantic knowledge chunks, episodic history, and account dossier | PASSED | 2026-11-30 |
| TC-MEM-017 | `memory.service` / `memory.memory_service` | test_memory_persistence_across_sessions: multi-session working state purge, episodic history tracking, and long-term dossier persistence (F18) | PASSED | 2026-11-30 |
| TC-AGT-001 | `agents.state` | create_initial_agent_state initialization of canonical AgentState schema across all 12 nodes with safe invariants (F1, F18) | PASSED | 2026-11-30 |
| TC-AGT-002 | `agents.state` | Partial dictionary state updates, execution history accumulation (node_history), and error recording | PASSED | 2026-11-30 |
| TC-AGT-003 | `agents.state` | Strongly-typed Pydantic output schemas for all 11 specialist agent nodes with to_state_update() | PASSED | 2026-11-30 |
| TC-AGT-004 | `backend.app.core.llm` | FakeChatModel.with_structured_output sync and async execution returning validated Pydantic instances offline (N1, N2) | PASSED | 2026-11-30 |
| TC-AGT-005 | `backend.app.core.llm` | Fake LLM registration of custom canned responses and validation against canonical TechOps Enterprise Reference Scenario | PASSED | 2026-11-30 |
| TC-AGT-006 | `agents.nodes.intake_classify` | Ingest email, parse sender display name and domain, extract intent, sentiment, and urgency (F2) | PASSED | 2026-11-30 |
| TC-AGT-007 | `agents.nodes.intake_classify` | Gate SPAM automatically: classify spam score, archive without human review (workflow_status="ARCHIVED_SPAM") (F3) | PASSED | 2026-11-30 |
| TC-AGT-008 | `agents.nodes.intake_classify` | Deterministic heuristic spam detection fallback when external LLM is unconfigured or fails | PASSED | 2026-11-30 |
| TC-AGT-009 | `agents.nodes.intake_classify` | Untrusted inbound email body prompt injection isolation container wrapping (<untrusted_inbound_data>) (N8) | PASSED | 2026-11-30 |
| TC-AGT-010 | `agents.nodes.research_enrichment` | External firmographic enrichment via Tavily MCP: employee count, industry, HQ, revenue, and tech stack (F4) | PASSED | 2026-11-30 |
| TC-AGT-011 | `agents.nodes.research_enrichment` | Caching of structured firmographic dossier and research summary in working memory scratchpad (F18) | PASSED | 2026-11-30 |
| TC-AGT-012 | `agents.nodes.research_enrichment` | Graceful fallback and domain resolution when sender domain is missing or generic webmail provider | PASSED | 2026-11-30 |
| TC-AGT-013 | `agents.nodes.research_enrichment` | Untrusted web search snippets prompt injection defense via XML container encapsulation (N8) | PASSED | 2026-11-30 |
| TC-AGT-014 | `agents.nodes.crm_lookup` | Salesforce CRM contact & account query by email/domain with history tracking (F5) | PASSED | 2026-11-30 |
| TC-AGT-015 | `agents.nodes.crm_lookup` | Deduplication and net-new Lead creation linking to matched corporate Account ID (F5) | PASSED | 2026-11-30 |
| TC-AGT-016 | `agents.nodes.crm_lookup` | CRM context and interaction history persistence into working memory scratchpad (F18) | PASSED | 2026-11-30 |
| TC-AGT-017 | `agents.nodes.knowledge_retrieval` | Hybrid RAG retrieval (BM25 + dense + RRF + reranker) with canonical [DocID:Section] grounded citations (F6, F7) | PASSED | 2026-11-30 |
| TC-AGT-018 | `agents.nodes.knowledge_retrieval` | Deterministic KNOWLEDGE_GAP detection when top-k similarity is below min threshold (0.70) (F7) | PASSED | 2026-11-30 |
| TC-AGT-019 | `agents.nodes.knowledge_retrieval` | Caching of retrieval query, citations, and confidence in working memory scratchpad (F18) | PASSED | 2026-11-30 |
| TC-AGT-020 | `agents.nodes.lead_qualification` | Deterministic ICP lead scoring S in [0, 100] and golden 88.0 scenario replication (F8) | PASSED | 2026-11-30 |
| TC-AGT-021 | `agents.nodes.lead_qualification` | Lead tier categorization (TIER_1_ENTERPRISE, TIER_2_MIDMARKET, TIER_3_SELFSERVE, UNQUALIFIED) (F9) | PASSED | 2026-11-30 |
| TC-AGT-022 | `agents.nodes.lead_qualification` | Sales territory AE routing resolution and monetary Decimal ACV assignment (F9) | PASSED | 2026-11-30 |
| TC-AGT-023 | `agents.nodes.response_generator` | Grounded draft response generation with canonical inline [DocID:Section] citations (F7) | PASSED | 2026-11-30 |
| TC-AGT-024 | `agents.nodes.response_generator` | Deterministic blocking and neutralization of ungrounded or hallucinated claims ([UNGROUNDED:<token>]) (F7) | PASSED | 2026-11-30 |
| TC-AGT-025 | `agents.nodes.response_generator` | KNOWLEDGE_GAP state interception: blocks factual claims and routes safe deferral to specialist review (F7) | PASSED | 2026-11-30 |
| TC-AGT-026 | `agents.nodes.policy_eval` | Deterministic HITL gate trigger evaluation: deal size > $25,000 threshold (F10) | PASSED | 2026-11-30 |
| TC-AGT-027 | `agents.nodes.policy_eval` | Policy evaluation triggers: FRUSTRATED sentiment, P1 urgency, and KNOWLEDGE_GAP (F10) | PASSED | 2026-11-30 |
| TC-AGT-028 | `agents.nodes.policy_eval` | Auto-bypass policy evaluation for clean low-value inquiries (requires_hitl=False, AUTO_BYPASS) (F10) | PASSED | 2026-11-30 |
| TC-AGT-029 | `agents.nodes.policy_eval` | Policy evaluation state and trigger reasons caching in working memory scratchpad (F18) | PASSED | 2026-11-30 |
| TC-AGT-030 | `agents.nodes.document_generate` | Pre-meeting briefing packet PDF generation with executive prospect dossier and grounded citations (F14) | PASSED | 2026-11-30 |
| TC-AGT-031 | `agents.nodes.document_generate` | Object storage persistence with deterministic SHA-256 hash, URL generation, and page count verification (F14) | PASSED | 2026-11-30 |
| TC-AGT-032 | `agents.nodes.document_generate` | Graceful fallback and minimal state handling for pre-meeting briefing packet generation | PASSED | 2026-11-30 |
| TC-AGT-033 | `agents.nodes.document_generate` | Multi-page PDF generation and precise xref offset construction with pypdf validation | PASSED | 2026-11-30 |
| TC-AGT-034 | `agents.nodes.document_generate` | Briefing packet document metadata caching in working memory scratchpad (F18) and calendar attachment readiness | PASSED | 2026-11-30 |
| TC-AGT-035 | `agents.nodes.dispatch_sync` | Tri-agent coordinated dispatch: outbound email transmission, calendar booking with video link & briefing packet, and CRM Lead/Activity sync (F12, F13, F14, F15) | PASSED | 2026-11-30 |
| TC-AGT-036 | `agents.nodes.dispatch_sync` | Human-edited draft override dispatch priority over autonomous draft (F12) | PASSED | 2026-11-30 |
| TC-AGT-037 | `agents.nodes.dispatch_sync` | Follow-up task creation with assigned AE, calculated due date, and tier priority (F16) | PASSED | 2026-11-30 |
| TC-AGT-038 | `agents.nodes.dispatch_sync` | Tool failure isolation: unhandled adapter error isolated, recorded in state['errors'], workflow proceeds without crash | PASSED | 2026-11-30 |
| TC-AGT-039 | `agents.nodes.dispatch_sync` | Exponential backoff retry recovery from transient external tool failures up to MAX_TOOL_RETRIES and working memory caching (F18) | PASSED | 2026-11-30 |
| TC-AGT-040 | `agents.nodes.followup_schedule` | Automated follow-up task and due date scheduling based on FOLLOWUP_SILENCE_DAYS (F16) | PASSED | 2026-11-30 |
| TC-AGT-041 | `agents.nodes.followup_schedule` | Lead status filtering: SPAM and UNQUALIFIED leads cleanly skipped from follow-up cadences | PASSED | 2026-11-30 |
| TC-AGT-042 | `agents.nodes.followup_schedule` | Meeting confirmation monitoring: schedules pre-meeting check-in when calendar event is booked | PASSED | 2026-11-30 |
| TC-AGT-043 | `agents.nodes.followup_schedule` | Stale lead re-engagement evaluation across progressive silence windows and interaction counts (F17) | PASSED | 2026-11-30 |
| TC-AGT-044 | `agents.nodes.followup_schedule` | Follow-up monitoring schedule caching in working memory scratchpad (F18) and telemetry tracing (F19) | PASSED | 2026-11-30 |
| TC-AGT-045 | `agents.nodes.audit_close` | Canonical enterprise close: commits episodic memory record, updates long-term account dossier, and emits completion telemetry (F18, F19) | PASSED | 2026-11-30 |
| TC-AGT-046 | `agents.nodes.audit_close` | Spam archival close: sets ARCHIVED_SPAM disposition, skips long-term memory updates, preserves immutable episodic audit trail | PASSED | 2026-11-30 |
| TC-AGT-047 | `agents.nodes.audit_close` | Audit log repository persistence: appends structured audit entry with node action history, citations, and execution telemetry | PASSED | 2026-11-30 |
| TC-AGT-048 | `agents.nodes.audit_close` | Telemetry event dispatch: emits WORKFLOW_COMPLETE event via tracer.event_writer with sanitized payload (F19) | PASSED | 2026-11-30 |
| TC-AGT-049 | `agents.nodes.audit_close` | Working memory caching: writes final closing disposition and session metrics to scratchpad (F18) | PASSED | 2026-11-30 |
| TC-WFL-001 | `agents.graph` | LangGraph StateGraph topology verification: GRAPH_NODES has exactly 12 nodes matching OCC frontend contracts (F1-F20) | PASSED | 2026-12-01 |
| TC-WFL-002 | `agents.graph` | CompiledStateGraph structure: registers all 12 nodes, START entrypoint, and checkpointer instance | PASSED | 2026-12-01 |
| TC-WFL-003 | `agents.graph` | Conditional routing `route_intake`: routes spam directly to `audit_close`, legitimate inquiries to `research_enrichment` (F3) | PASSED | 2026-12-01 |
| TC-WFL-004 | `agents.graph` | Conditional routing `route_policy_eval`: routes high-stakes inquiries to `hitl_wait`, clean inquiries to `dispatch_sync` (F10) | PASSED | 2026-12-01 |
| TC-WFL-005 | `agents.graph` | Conditional routing `route_hitl_wait`: routes approval to `dispatch_sync`, operator rejection to `audit_close` (F11) | PASSED | 2026-12-01 |
| TC-WFL-006 | `agents.graph` | End-to-end spam short-circuiting: inbound spam terminates at `audit_close` with `ARCHIVED_SPAM`, bypassing CRM and dispatch | PASSED | 2026-12-01 |
| TC-WFL-007 | `agents.graph` | End-to-end autonomous flow: clean inquiry bypassing HITL flows across all nodes to completion with `COMPLETED` and `email_sent=True` | PASSED | 2026-12-01 |
| TC-WFL-008 | `agents.graph` | Durable pause-and-resume execution: high-stakes inquiry interrupts before `hitl_wait`, checkpoints state, and resumes to completion | PASSED | 2026-12-01 |
| TC-WFL-009 | `agents.graph` | Operator rejection flow: human review rejection in OCC routes from `hitl_wait` directly to `audit_close` with `REJECTED`, suppressing dispatch | PASSED | 2026-12-01 |
| TC-TEL-001 | `agents.nodes` | Tracer injection and fallback: nodes accept custom `NodeTracer` or fall back cleanly to global singleton (F19) | PASSED | 2026-12-01 |
| TC-TEL-002 | `agents.nodes` | Complete node lifecycle tracing: all 12 specialist nodes record `NODE_START` and `NODE_TRANSITION` with structured output payloads (F19) | PASSED | 2026-12-01 |
| TC-TEL-003 | `agents.nodes` | External tool call telemetry: tool invocations recorded as `TOOL_CALL` events across CRM, Calendar, Email, Search, and PDF generation | PASSED | 2026-12-01 |
| TC-TEL-004 | `agents.nodes.policy_eval` | HITL pause event telemetry: `HITL_PAUSED` event recorded with deal size and trigger reasons when human review gate triggers (F11, F19) | PASSED | 2026-12-01 |
| TC-TEL-005 | `agents.nodes.audit_close` | Workflow completion telemetry: `WORKFLOW_COMPLETE` event recorded with final disposition and execution duration | PASSED | 2026-12-01 |
| TC-TEL-006 | `agents.nodes` | Telemetry error recording: unhandled node exceptions record `NODE_ERROR` before re-raising | PASSED | 2026-12-01 |
| TC-TEL-007 | `agents.graph` | End-to-end graph telemetry wiring: `build_graph(tracer=...)` propagates telemetry events across full graph execution | PASSED | 2026-12-01 |
| TC-TEL-008 | `backend.app.core.observability` | PII and secret sanitization: customer emails, phone numbers, and API tokens masked in persisted event payloads (F19) | PASSED | 2026-12-01 |
| TC-TEL-009 | `backend.app.core.observability` | Non-blocking telemetry insulation: unexpected writer / Redis / DB failure never crashes node or graph execution (F19) | PASSED | 2026-12-01 |
| TC-INB-001 | `backend.app.api.inbound` | Inbound email webhook returns HTTP 202 Accepted with exact API contract format (session_id, telemetry_stream_url, status_poll_url, trace_id) (F1) | PASSED | 2026-12-01 |
| TC-INB-002 | `backend.app.api.inbound` | Immediate persistence of WorkflowSession and InboundInquiry DB records before background dispatch (F1) | PASSED | 2026-12-01 |
| TC-INB-003 | `backend.app.api.inbound` | Validation guards: 400 Bad Request on empty or whitespace body, 422 Unprocessable Entity on invalid email addresses | PASSED | 2026-12-01 |
| TC-INB-004 | `backend.app.api.inbound` | Backwards-compatible body alias: accepts either `body_text` or `body` payload keys | PASSED | 2026-12-01 |
| TC-INB-005 | `backend.app.api.inbound` | Asynchronous BackgroundTasks execution: runs compiled LangGraph workflow to completion and updates session status | PASSED | 2026-12-01 |
| TC-INB-006 | `backend.app.api.inbound` | End-to-end spam short-circuiting: spam inbound email updates session status to `ARCHIVED_SPAM` (F3) | PASSED | 2026-12-01 |
| TC-INB-007 | `backend.app.api.inbound` | Prompt injection containment: hostile prompts detected and securely isolated in `<untrusted_inbound_data>` (N8) | PASSED | 2026-12-01 |
| TC-SSE-001 | `backend.app.api.workflows` | SSE event stream enforces authentication and rejects unauthenticated requests with 401 (F19) | PASSED | 2026-12-01 |
| TC-SSE-002 | `backend.app.api.workflows` | SSE event stream accessible to all 4 RBAC roles with `text/event-stream`, `no-cache`, and `X-Accel-Buffering: no` headers | PASSED | 2026-12-01 |
| TC-SSE-003 | `backend.app.api.workflows` | SSE event stream returns 404 Not Found for nonexistent workflow UUID before streaming starts | PASSED | 2026-12-01 |
| TC-SSE-004 | `backend.app.api.workflows` | Historical event replay in canonical SSE format (`id`, `event`, `data`) with automatic PII masking (F19) | PASSED | 2026-12-01 |
| TC-SSE-005 | `backend.app.api.workflows` | `Last-Event-ID` header resumption replays strictly subsequent events without duplicates | PASSED | 2026-12-01 |
| TC-SSE-006 | `backend.app.api.workflows` | Live pub/sub SSE streaming delivers real-time events for `RUNNING` workflow and closes cleanly on `workflow_complete` | PASSED | 2026-12-01 |
| TC-SSE-007 | `backend.app.api.workflows` | `PAUSED_HITL` workflow stream replays up to `hitl_paused` event and closes cleanly without hanging | PASSED | 2026-12-01 |
| TC-SSE-008 | `backend.app.api.workflows` | Snapshot mode (`?follow=false`) immediately returns recorded events for active `RUNNING` workflows | PASSED | 2026-12-01 |
| TC-SSE-009 | `backend.app.schemas.workflow` | `GET /api/v1/workflows/{id}` normalizes complex LangGraph `AgentState` snapshots (`icp_score`, `hitl_reasons`, citation dicts, `node_history`) | PASSED | 2026-12-01 |
| TC-SSE-010 | `backend.app.api.workflows` | End-to-end F1+F19 flow from `POST /api/v1/inbound/email` to `GET /api/v1/workflows/{id}` polling and `GET /api/v1/workflows/{id}/events` SSE stream | PASSED | 2026-12-01 |
| TC-HITL-001 | `backend.app.api.approvals` | All HITL approval endpoints reject unauthenticated requests with 401 Unauthorized | PASSED | 2026-12-01 |
| TC-HITL-002 | `backend.app.api.approvals` | RBAC enforcement (F20): `viewer` and `sdr` roles receive 403 Forbidden across all 5 HITL approval endpoints | PASSED | 2026-12-01 |
| TC-HITL-003 | `backend.app.api.approvals` | Queue listing (`GET /api/v1/approvals`) for `operator`/`admin` with default `PENDING` filter, `status=ALL/APPROVED`, and pagination | PASSED | 2026-12-01 |
| TC-HITL-004 | `backend.app.api.approvals` | Single approval dossier (`GET /api/v1/approvals/{id}`) returns deal value, reasons, draft, citations, and 404 when missing | PASSED | 2026-12-01 |
| TC-HITL-005 | `backend.app.api.approvals` | `POST /api/v1/approvals/{id}/approve` transitions to `APPROVED`, updates linked `WorkflowSession`, and appends immutable `ExecutionAuditLog` (F11, N5) | PASSED | 2026-12-01 |
| TC-HITL-006 | `backend.app.api.approvals` | Anti-replay guard (F11): second `/approve`, `/reject`, or `/modify` on a resolved item returns 409 Conflict | PASSED | 2026-12-01 |
| TC-HITL-007 | `backend.app.api.approvals` | Decision endpoints (`/approve`, `/reject`, `/modify`) return 404 Not Found for nonexistent approval UUIDs | PASSED | 2026-12-01 |
| TC-HITL-008 | `backend.app.api.approvals` | `POST /api/v1/approvals/{id}/reject` enforces non-blank rationale (422), sets `REJECTED`, and halts linked workflow dispatch | PASSED | 2026-12-01 |
| TC-HITL-009 | `backend.app.api.approvals` | `POST /api/v1/approvals/{id}/modify` persists human-edited draft override (`human_edited_draft`) and resumes dispatch (F12) | PASSED | 2026-12-01 |
| TC-HITL-010 | `backend.app.schemas.approval` | Exact `Decimal` monetary precision (`NUMERIC(12,2)`) preserved with zero float drift across DB and JSON serialization | PASSED | 2026-12-01 |
| TC-HW-001 | `agents.nodes.hitl_wait` | Entering `hitl_wait` in `PENDING` state persists `HitlApprovalQueue` row with exact `Decimal` ACV, pushes `HITL_PAUSED` SSE event with `hitl_queue_id`, and updates working memory (F11, F18, F19) | PASSED | 2026-12-01 |
| TC-HW-002 | `backend.app.services.approval_service` | `enqueue_from_agent_state` is idempotent on duplicate `task_id` without violating unique anti-replay constraint | PASSED | 2026-12-01 |
| TC-HW-003 | `agents.nodes.hitl_wait` | Resuming `hitl_wait` on `APPROVED`/`MODIFIED` skips re-enqueue, suppresses duplicate `HITL_PAUSED`, and preserves `human_edited_draft` override (F12) | PASSED | 2026-12-01 |
| TC-HW-004 | `agents.nodes.hitl_wait` | Resuming `hitl_wait` on `REJECTED` sets `workflow_status=REJECTED` for direct routing to `audit_close` | PASSED | 2026-12-01 |
| TC-HW-005 | `backend.app.api.inbound` | End-to-end F11 loop: `POST /api/v1/inbound/email` -> LangGraph `interrupt_before=["hitl_wait"]` -> `hitl_approval_queue` -> `GET /api/v1/approvals` -> SSE `event: hitl_paused` -> `POST /api/v1/approvals/{id}/approve` | PASSED | 2026-12-01 |
| TC-DEMO-001 | `scripts.demo` | Canonical `make demo` executes all 12 LangGraph nodes offline, reproduces golden ICP=88 (`TIER_1_ENTERPRISE`), ACV > $25k, HITL pause/approve, dispatch, and passes trace validation (N4) | PASSED | 2026-12-01 |
| TC-DEMO-002 | `scripts.demo` | `format_demo_report` prints every node stage in exact canonical order with telemetry timings, citations, ICP score, and `TRACE VALIDATION: PASSED` | PASSED | 2026-12-01 |
| TC-DEMO-003 | `scripts.demo` | Custom `BODY` override and `--reject` mode halt outbound dispatch (`email_sent=False`, `workflow_status=REJECTED`) | PASSED | 2026-12-01 |
| TC-DEMO-004 | `scripts.demo` | `validate_demo_trace` catches missing nodes and violated golden invariants | PASSED | 2026-12-01 |
| TC-DEMO-005 | `scripts.demo` | `python3 -m scripts.demo --json` CLI returns exit code 0 with structured JSON trace summary | PASSED | 2026-12-01 |
| TC-FE-001 | `frontend/package.json` | Declares Next.js 15, React 19, TypeScript, Tailwind CSS, port `:3001` dev script, `build`, `lint`, and `type-check` | PASSED | 2026-12-01 |
| TC-FE-002 | `frontend/src/app` | App Router layout, `AppShell`/`SidebarNav`/`TopHeader`, and primary OCC routes (`/`, `/workflows`, `/approvals`, `/accounts`, `/knowledge`) exist | PASSED | 2026-12-01 |
| TC-FE-003 | `frontend/tailwind.config.ts` | Tailwind CSS config and `globals.css` define NEXORA OCC design tokens and directives | PASSED | 2026-12-01 |
| TC-FE-004 | `frontend/src` | Layering & security audit: zero `SUPABASE_SERVICE_ROLE_KEY` or LLM API keys present in frontend source | PASSED | 2026-12-01 |
| TC-API-FE-001 | `frontend/src/lib/api` | Typed API client module files (`types.ts`, `client.ts`, `sse.ts`, `index.ts`) exist | PASSED | 2026-12-01 |
| TC-API-FE-002 | `frontend/src/lib/api/client.ts` | Mirrors every route across all 8 endpoint groups documented in `docs/API_CONTRACT.md` | PASSED | 2026-12-01 |
| TC-API-FE-003 | `frontend/src/lib/api/types.ts` | Enforces 4-role `UserRole`, 6-type `WorkflowEventType`, and `Decimal`-safe `string` monetary types | PASSED | 2026-12-01 |
| TC-API-FE-004 | `frontend/src/lib/api/sse.ts` | Enforces Bearer auth header, `X-Request-ID`/`X-Trace-Id`, `Last-Event-ID`, `Retry-After` error handling, and zero hardcoded secrets | PASSED | 2026-12-01 |
| TC-AUTH-FE-001 | `frontend/src/lib/auth` | `rbac.ts`, `AuthContext.tsx`, `RoleGuard.tsx`, and `/login` page exist | PASSED | 2026-12-01 |
| TC-AUTH-FE-002 | `frontend/src/components/auth/RoleGuard.tsx` | Proves F20: `canApproveHitl` permits only `operator`/`admin` and disables `ApproveActionButton` for `viewer`/`sdr` | PASSED | 2026-12-01 |
| TC-AUTH-FE-003 | `frontend/src/lib/auth/AuthContext.tsx` | Wires `apiClient.setTokenGetter`, `sessionStorage` JWT lifecycle, `/auth/me` hydration, and `/auth/refresh` rotation | PASSED | 2026-12-01 |
| TC-AUTH-FE-004 | `frontend/src/app/layout.tsx` | RootLayout wraps in `AuthProvider`, `TopHeader` displays RBAC role pill & auth actions, `/login` provides persona quick-fill | PASSED | 2026-12-01 |
| TC-BROWSE-FE-001 | `frontend/src/app` | `StatusBadge.tsx`, `/accounts`, `/accounts/[id]`, and `/workflows` browse views exist | PASSED | 2026-12-01 |
| TC-BROWSE-FE-002 | `frontend/src/components/ui/StatusBadge.tsx` | Supports all canonical workflow lifecycle statuses and ICP tier badges | PASSED | 2026-12-01 |
| TC-BROWSE-FE-003 | `frontend/src/app/accounts` | Account browser & contact dossier wire `apiClient.accounts.list`, `get`, and `listContacts` with search/tier filters | PASSED | 2026-12-01 |
| TC-BROWSE-FE-004 | `frontend/src/app/workflows/page.tsx` | Workflow session list wires `apiClient.workflows.list` with status filter pills, `WorkflowStatusBadge`, and trace links | PASSED | 2026-12-01 |
| TC-WF-FE-001 | `frontend/src/app/workflows/[id]` | Workflow detail page, `ProspectDossierPanel`, and `DraftPreviewPanel` exist | PASSED | 2026-12-01 |
| TC-WF-FE-002 | `frontend/src/app/workflows/[id]/page.tsx` | Live 2s status polling (`apiClient.workflows.get`) with terminal-state stop guard and 12-node pipeline bar (F1, F19) | PASSED | 2026-12-01 |
| TC-WF-FE-003 | `frontend/src/components/workflows` | `ProspectDossierPanel` & `DraftPreviewPanel` render ICP score, tier, Decimal ACV, HITL banner, draft, and grounded citations | PASSED | 2026-12-01 |
| TC-TRACE-FE-001 | `frontend/src/components/workflows/EventTimeline.tsx` | Live SSE `EventTimeline` component exists | PASSED | 2026-12-01 |
| TC-TRACE-FE-002 | `frontend/src/components/workflows/EventTimeline.tsx` | Connects via `streamWorkflowEvents` with `AbortController`, renders tool call cards, `[DocID:Section]` citation links to `/knowledge`, and proportional latency bars (F19) | PASSED | 2026-12-01 |
| TC-TRACE-FE-003 | `frontend/src/app/workflows/[id]/page.tsx` | Workflow detail page mounts `EventTimeline` below dossier and draft panels | PASSED | 2026-12-01 |
| TC-HITL-FE-001 | `frontend/src/app/approvals` | `HitlReviewPane.tsx` and `/approvals/page.tsx` exist | PASSED | 2026-12-01 |
| TC-HITL-FE-002 | `frontend/src/components/approvals/HitlReviewPane.tsx` | Split-pane inquiry/dossier left + editable draft/citations right with `ApproveActionButton` wired to `approve`, `reject`, `modify` (F11, F12, F20) | PASSED | 2026-12-01 |
| TC-HITL-FE-003 | `frontend/src/app/approvals/page.tsx` | Queue selector, status filters, RBAC operator/admin guard, and `HitlReviewPane` integration | PASSED | 2026-12-01 |
| TC-KB-FE-001 | `frontend/src/app/knowledge` | `UploadDropzone.tsx` and `/knowledge/page.tsx` exist | PASSED | 2026-12-01 |
| TC-KB-FE-002 | `frontend/src/components/knowledge/UploadDropzone.tsx` | Enforces `.md`/`.txt`/`.pdf` allowlist, 10 MB cap (N7), drag-and-drop/file picker, `apiClient.knowledge.upload`, and admin RBAC guard (F20) | PASSED | 2026-12-01 |
| TC-KB-FE-003 | `frontend/src/app/knowledge/page.tsx` | Lists indexed documents with citation chunk counts, SHA-256 digest, `?citation=` deep-link filtering, and admin-only delete button (F6, F20) | PASSED | 2026-12-01 |
| TC-EVAL-001 | `tests/evaluation/datasets/eval_cases.json` | 10-case evaluation dataset covering canonical enterprise, mid-market, self-serve, discount/frustrated HITL, spam, knowledge gap, and prompt injection | PASSED | 2026-12-01 |
| TC-EVAL-002 | `tests/evaluation/evaluate.py` | Executes all eval cases 100% offline against real HybridRetriever, GuardrailsSanitizer, `agents/rules.py`, and citation verifier; all 6 CI thresholds pass (§3.3) | PASSED | 2026-12-01 |
| TC-EVAL-003 | `tests/evaluation/evaluate.py` | `check_thresholds` detects metric regressions below CI floors across all 6 metrics | PASSED | 2026-12-01 |
| TC-EVAL-004 | `tests/evaluation/evaluate.py` | `python3 -m tests.evaluation.evaluate --json` (`make eval`) exits 0 and emits structured JSON scorecard | PASSED | 2026-12-01 |
| TC-INT-001 | `tests/integration/test_platform_requirements.py` | Canonical enterprise scenario end-to-end offline proving F1-F2, F4-F16, F18-F19, N1, N4 (<= 10s), N10 | PASSED | 2026-12-01 |
| TC-INT-002 | `tests/integration/test_platform_requirements.py` | SPAM auto-archive short-circuit without HITL escalation or outbound dispatch (F3) | PASSED | 2026-12-01 |
| TC-INT-003 | `tests/integration/test_platform_requirements.py` | Follow-Up Agent stale-lead re-engagement scheduling after `FOLLOWUP_SILENCE_DAYS` (F17) | PASSED | 2026-12-01 |
| TC-INT-004 | `tests/integration/test_platform_requirements.py` | RBAC approval gate (F20), `X-Request-ID`/`X-Trace-Id` headers (N5), and Redis token-bucket rate limiter (N6) | PASSED | 2026-12-01 |
| TC-INT-005 | `tests/integration/test_platform_requirements.py` | 8 provider-agnostic LLM backends (N2) and replaceable `VectorStoreService` protocol compliance (N3) | PASSED | 2026-12-01 |
| TC-INT-006 | `tests/integration/test_platform_requirements.py` | Upload extension/10 MB size cap (N7) and `hostile_vendor_note.md` prompt injection containment & HITL immunity (N8) | PASSED | 2026-12-01 |
| TC-INT-007 | `tests/integration/test_platform_requirements.py` | `ApprovalService.expire_stale_items` auto-rejects PENDING items older than `HITL_EXPIRY_HOURS` (48h), syncs session, and logs immutable audit event (N9) | PASSED | 2026-12-01 |
| TC-DOC-001 | `backend/Dockerfile`, `frontend/Dockerfile` | Multi-stage backend/frontend Dockerfiles and root/frontend `.dockerignore` files exist | PASSED | 2026-12-01 |
| TC-DOC-002 | `backend/Dockerfile` | Enforces 2-stage Python 3.12-slim build (`builder` -> `runtime`), non-root `USER nexora`, `/health` HEALTHCHECK, port 8000, and zero embedded secrets | PASSED | 2026-12-01 |
| TC-DOC-003 | `frontend/Dockerfile` | Enforces 3-stage Node 22-alpine standalone build (`deps` -> `builder` -> `runner`), non-root `USER nextjs`, HEALTHCHECK, port 3001, and `output: "standalone"` | PASSED | 2026-12-01 |
| TC-DOC-004 | `.dockerignore` | Root and frontend `.dockerignore` exclude `.git`, `.env`, `.venv`, caches, `node_modules`, and `.terraform` state | PASSED | 2026-12-01 |
| TC-CMP-001 | `docker-compose.yml` | Valid Compose v2 YAML declaring `postgres`, `redis`, `backend`, and `frontend` services | PASSED | 2026-12-01 |
| TC-CMP-002 | `docker-compose.yml` | Wires `pgvector/pgvector:pg16` + `schema.sql`, `redis:7-alpine`, FastAPI `:8000`, Next.js `:3001`, `service_healthy` dependencies, persistent volumes, and `nexora_net` | PASSED | 2026-12-01 |
| TC-CMP-003 | `docker-compose.yml` | Zero hardcoded live API keys or service-role secrets in Compose definition | PASSED | 2026-12-01 |
| TC-CI-001 | `.github/workflows/ci-cd.yml` | CI/CD workflow and AWS/Azure/GCP multi-cloud Terraform roots exist | PASSED | 2026-12-01 |
| TC-CI-002 | `.github/workflows/ci-cd.yml` | Enforces 6-stage pipeline (`lint`, `test` with pytest/eval/demo, `build`, `docker-push`, `terraform-plan` matrix, and `deploy` gated by `environment: production`) | PASSED | 2026-12-01 |
| TC-CI-003 | `terraform/{aws,azure,gcp}/main.tf` | Multi-cloud Terraform parity across AWS (`s3`+`dynamodb_table`), Azure (`azurerm`), and GCP (`gcs`) remote state locking | PASSED | 2026-12-01 |
| TC-DEVOPS-001 | `deploy/agent.py` | Golden DevOps scenario: 4-resource Terraform plan with 1 deletion flags risk >= MEDIUM, sets `requires_human_approval=True`, and blocks auto-apply | PASSED | 2026-12-01 |
| TC-DEVOPS-002 | `deploy/agent.py` | Deploy log analyzer detects CrashLoopBackOff / HTTP 503 health check failure and recommends rollback | PASSED | 2026-12-01 |
| TC-DEVOPS-003 | `deploy/agent.py` | Healthy deploy log reports zero failures and `recommend_rollback=False` | PASSED | 2026-12-01 |
| TC-DEVOPS-004 | `backend/app/api/devops.py` | Group 7 routes (`POST /api/v1/devops/telemetry`, `POST /api/v1/devops/plans/{id}/approve`) enforce operator/admin RBAC (403 for viewer) and anti-replay (409) | PASSED | 2026-12-01 |
