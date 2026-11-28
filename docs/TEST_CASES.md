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
