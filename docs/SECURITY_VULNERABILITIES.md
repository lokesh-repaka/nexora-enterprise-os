# Security Vulnerabilities & Threat Audit Ledger

| Finding ID | Date Audited | Severity | CWE / Threat Category | Description | Status & Remediation |
|---|---|---|---|---|---|
| SEC-001 | 2026-11-28 | LOW (Precautionary) | CWE-532 (Information Exposure Through Log Files) | PII (emails and phone numbers) in logs | **Remediated**: Built-in regex scrubbing via `mask_pii()` in `JSONFormatter` masks all emails and phone numbers. |
| SEC-002 | 2026-11-28 | HIGH (Design Governance) | Floating-point inaccuracy in financial calculations | Inappropriate float representation for monetary thresholds | **Remediated**: Enforced `Decimal` for `HITL_DEAL_VALUE_THRESHOLD` (`Decimal("25000.00")`). |
| SEC-003 | 2026-11-28 | MEDIUM (Credential Leakage) | CWE-798 (Hardcoded Credentials) | Raw API keys in settings | **Remediated**: Provider secrets typed as `str | None` with `SecretStr` encapsulation in LLM factory. |
| SEC-004 | 2026-11-28 | MEDIUM (Audit Trail) | CWE-778 (Insufficient Logging & Traceability) | Uncorrelated HTTP requests in distributed operations | **Remediated**: Enforced `RequestContextMiddleware` injecting and returning unique `X-Request-ID` and `X-Trace-Id` headers. |
| SEC-005 | 2026-11-28 | HIGH (Isolation) | CWE-319 (Cleartext Transmission / Exfiltration Risk) | Accidental live cloud calls during automated test execution | **Remediated**: Enforced autouse `offline_env` fixture overriding all endpoints with `FakeChatModel`, `FakeEmbeddings`, in-memory vector store, and `fakeredis`. |
