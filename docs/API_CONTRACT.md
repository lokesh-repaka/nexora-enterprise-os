# TechOps Corp — API Contract & Endpoint Specification

> **Version:** 1.0.0  
> **Status:** Production Specification  
> **Base URLs:**  
> - API Gateway: `http://localhost:8000/api/v1`  
> - Core Identity: `http://localhost:8000/auth` (and `/api/v1/auth`)  
> - System Health: `http://localhost:8000/health`  
> **Authentication:** Bearer JWT in `Authorization` header  
> **Traceability & Correlation:** `X-Request-ID` and `X-Trace-Id` headers mandatory on all requests and responses  

---

## 1. Global Platform Invariants

### 1.1 HTTP Headers & Rate Limiting (N5, N6)
Every incoming request passes through the canonical middleware stack:

| Header Name | Type | Direction | Description |
|---|---|---|---|
| `Authorization` | String | Request | `Bearer <JWT_ACCESS_TOKEN>` required on protected endpoints |
| `X-Request-ID` | UUID / String | Both | Unique request identifier. Generated if not supplied |
| `X-Trace-Id` | UUID / String | Both | Distributed trace correlation identifier. Propagated through all agent events |
| `X-RateLimit-Limit` | Integer | Response | Maximum token-bucket capacity per minute (`RATE_LIMIT_PER_MINUTE`, default 60) |
| `X-RateLimit-Remaining` | Integer | Response | Tokens remaining in current bucket |
| `X-RateLimit-Reset` | Integer | Response | Seconds until token bucket is fully replenished |
| `Retry-After` | Integer | Response (429) | Seconds client must wait before retrying when throttled |

### 1.2 Role-Based Access Control (RBAC) Matrix (CLAUDE.md §2)

| Role | Hierarchy Level | Capabilities | Restrictions |
|---|---|---|---|
| `viewer` | Level 1 (Base) | Read-only dashboards, workflow timeline inspection, account dossiers | Cannot approve, mutate, or trigger workflows |
| `sdr` | Level 2 (Sales) | Viewer access + assigned lead lists, calendar bookings, follow-up tasks | Cannot approve HITL items above Tier 1 |
| `operator` | Level 3 (Operations) | Viewer access + approve/reject HITL queue items, trace inspection, override workflows | Cannot configure system thresholds, delete accounts |
| `admin` | Level 4 (Admin) | Full superset: configure HITL thresholds, reindex knowledge, manage users, delete contacts | — |

### 1.3 Standard Error Envelope (RFC 7807 Compatible)
All non-2xx responses return a consistent JSON schema:
```json
{
  "detail": "Descriptive human-readable error explanation",
  "error_code": "ERR_INSUFFICIENT_PERMISSIONS",
  "request_id": "98f12a80-e9c1-4351-9f93-0182f768b012",
  "trace_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "timestamp": "2026-11-28T22:15:00.000000Z"
}
```

#### Standard HTTP Status Codes:
- `200 OK`: Successful synchronous retrieval or state mutation.
- `201 Created`: Resource successfully provisioned (e.g., knowledge upload).
- `202 Accepted`: Asynchronous workflow scheduled and acknowledged.
- `400 Bad Request`: Malformed payload, invalid JSON, or schema validation error.
- `401 Unauthorized`: Missing, expired, or invalid authentication token.
- `403 Forbidden`: Insufficient RBAC role privileges.
- `404 Not Found`: Target entity or session identifier not located.
- `429 Too Many Requests`: Redis token-bucket rate limit exceeded.
- `500 Internal Server Error`: Unhandled system exception or backing service failure.

---

## 2. API Endpoint Groups

```mermaid
graph TD
    Client[Browser / OCC / Webhook] --> Gate[FastAPI Gateway :8000]
    Gate --> Health[1. System & Health]
    Gate --> Auth[2. Identity & Authentication]
    Gate --> Inbound[3. Inbound & Workflows]
    Gate --> Approvals[4. HITL Governance]
    Gate --> CRM[5. Accounts & Contacts]
    Gate --> RAG[6. Knowledge Base]
    Gate --> DevOps[7. DevOps Telemetry]
    Gate --> Audit[8. Execution Audit Logs]
```

---

### Group 1: System & Health

#### `GET /health`
- **Description:** Basic liveness probe for load balancers and orchestrators.
- **RBAC:** Public (unauthenticated).
- **Responses:**
  - `200 OK`: `{"status": "healthy", "service": "techops-backend", "version": "1.0.0"}`

#### `GET /health/ready`
- **Description:** Comprehensive readiness probe asserting live connectivity to all backing dependencies.
- **RBAC:** Public (unauthenticated).
- **Responses:**
  - `200 OK`: All critical backing services healthy.
  - `503 Service Unavailable`: One or more services degraded.
- **Response Schema:**
```json
{
  "status": "ready",
  "services": {
    "database": {"status": "ready", "dialect": "postgresql"},
    "redis": {"status": "ready", "type": "fakeredis"},
    "vector_store": {"status": "ready", "backend": "memory"},
    "llm": {"status": "ready", "provider": "fake", "model": "fake-default"}
  },
  "timestamp": "2026-11-28T22:15:00.000000Z"
}
```

---

### Group 2: Identity & Authentication

#### `POST /auth/login` (Alias: `POST /api/v1/auth/login`)
- **Description:** Authenticate user credentials and issue signed JWT access and refresh tokens. Supports both JSON and `application/x-www-form-urlencoded` payloads.
- **RBAC:** Public.
- **Request Body (JSON):**
```json
{
  "email": "operator@techopscorp.com",
  "password": "demo_password"
}
```
- **Responses:**
  - `200 OK`:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400,
  "user": {
    "id": "00000000-0000-4000-a000-000000000002",
    "email": "operator@techopscorp.com",
    "name": "Operations Lead",
    "role": "operator"
  }
}
```
  - `401 Unauthorized`: Invalid credentials.

#### `POST /auth/refresh` (Alias: `POST /api/v1/auth/refresh`)
- **Description:** Rotate refresh token and issue a newly signed access token.
- **RBAC:** Public.
- **Request Body:**
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```
- **Responses:**
  - `200 OK`: Returns new `access_token`, `refresh_token`, and `user` profile.
  - `401 Unauthorized`: Expired or malformed refresh token.

#### `GET /auth/me` (Alias: `GET /api/v1/auth/me`)
- **Description:** Retrieve currently authenticated user identity and role assignment.
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Responses:**
  - `200 OK`: User profile object.
  - `401 Unauthorized`: Missing or invalid Bearer token.

---

### Group 3: Inbound Webhooks & Workflow Orchestration

#### `POST /api/v1/inbound/email`
- **Description:** Ingests raw inbound customer emails, wraps content in `<untrusted_inbound_data>` delimiters, schedules the LangGraph agent workflow as an asynchronous `BackgroundTask`, and immediately returns execution references (`F1`).
- **RBAC:** Public (with HMAC webhook signature or API key in production).
- **Request Body:**
```json
{
  "message_id": "msg_techcorp_001",
  "sender": "david.chen@techcorp.com",
  "recipient": "sales@techopscorp.com",
  "subject": "Inquiry: TechOps Corp Enterprise Tier & Security Controls",
  "body_text": "Hi TechOps team,\n\nWe are evaluating your Autonomous Operations Agent for our 800-seat engineering organization. Do you support SOC-2 Type II, Okta SCIM 2.0, and what are the pricing tiers?\n\nBest,\nDavid Chen\nVP of Technology, TechCorp",
  "received_at": "2026-11-28T22:00:00Z"
}
```
- **Responses:**
  - `202 Accepted`:
```json
{
  "session_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "status": "ACCEPTED",
  "telemetry_stream_url": "/api/v1/workflows/3fa85f64-5717-4562-b3fc-2c963f66afa6/events",
  "status_poll_url": "/api/v1/workflows/3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "trace_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7"
}
```
  - `400 Bad Request`: Malformed email payload or empty body.

#### `GET /api/v1/workflows`
- **Description:** List workflow execution sessions with pagination, status filters, and prospect domain filtering.
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Query Parameters:**
  - `page`: Integer (default 1)
  - `size`: Integer (default 20, max 100)
  - `status`: String (optional: `PENDING`, `RUNNING`, `PAUSED_HITL`, `COMPLETED`, `FAILED`, `CANCELLED`)
- **Responses:**
  - `200 OK`: Paginated list of `WorkflowSession` items.

#### `GET /api/v1/workflows/{id}`
- **Description:** Polling endpoint for detailed workflow state, deterministic ICP lead score, current node status, and audit citations (`F19`).
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Responses:**
  - `200 OK`:
```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "inquiry_id": "1fa85f64-5717-4562-b3fc-2c963f66afa1",
  "state": "PAUSED_HITL",
  "lead_score": 88,
  "lead_tier": "TIER_1_ENTERPRISE",
  "estimated_acv": "48000.00",
  "requires_hitl": true,
  "hitl_reason": "Estimated deal size ($48,000.00) exceeds $25,000.00 deterministic threshold",
  "citations": [
    "[compliance:soc2_summary:scope]",
    "[pricing:enterprise_rate_card:tier_1]"
  ],
  "current_node": "hitl_gate",
  "created_at": "2026-11-28T22:00:00Z",
  "updated_at": "2026-11-28T22:00:03Z"
}
```
  - `404 Not Found`: Workflow session not found.

#### `GET /api/v1/workflows/{id}/events`
- **Description:** Server-Sent Events (SSE) streaming real-time node transitions, tool invocations, and timing metrics directly to the Operations Control Center (`F19`).
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Response MIME Type:** `text/event-stream`
- **Stream Event Types:**
  - `event: node_transition` — payload: `{"node": "classify_triage", "duration_ms": 230}`
  - `event: tool_call` — payload: `{"tool": "crm_lookup", "target": "techcorp.com", "result": "net_new"}`
  - `event: hitl_paused` — payload: `{"task_id": "task-hitl-001", "deal_size": 48000.00}`
  - `event: workflow_complete` — payload: `{"status": "COMPLETED", "total_duration_ms": 4200}`

---

### Group 4: Human-In-The-Loop (HITL) Governance & Approvals

#### `GET /api/v1/approvals`
- **Description:** List all pending HITL review requests requiring human operator sign-off.
- **RBAC:** `operator`, `admin`.
- **Responses:**
  - `200 OK`: Array of approval queue items with deal valuations and trigger rationales.

#### `GET /api/v1/approvals/{id}`
- **Description:** Retrieve detailed review dossier for a pending approval task, including draft email text, citations, and risk indicators.
- **RBAC:** `operator`, `admin`.
- **Responses:**
  - `200 OK`: Detailed HITL item object.
  - `404 Not Found`: Approval item not found.

#### `POST /api/v1/approvals/{id}/approve`
- **Description:** Approves the draft proposal, transitions status from `PENDING` to `APPROVED`, resumes the LangGraph state machine from checkpoint, and triggers dispatch (`F11`, `F12`, `F20`).
- **RBAC:** `operator`, `admin` strictly. (`sdr` and `viewer` receive `403 Forbidden`).
- **Request Body:**
```json
{
  "notes": "Approved enterprise pricing with standard Tier 1 annual commitment."
}
```
- **Responses:**
  - `200 OK`: `{"status": "APPROVED", "task_id": "task-hitl-001", "actor": "operator@techopscorp.com", "resumed": true}`
  - `403 Forbidden`: User role insufficient (`F20`).
  - `409 Conflict`: Task already resolved (anti-replay invariant).

#### `POST /api/v1/approvals/{id}/reject`
- **Description:** Rejects the proposal draft, marks task `REJECTED`, and halts outbound transmission.
- **RBAC:** `operator`, `admin`.
- **Request Body:**
```json
{
  "reason": "Competitor domain identified or unqualified prospect."
}
```
- **Responses:**
  - `200 OK`: `{"status": "REJECTED", "task_id": "task-hitl-001"}`

#### `POST /api/v1/approvals/{id}/modify`
- **Description:** Human overrides or edits proposal text, pricing terms, or citations before sign-off.
- **RBAC:** `operator`, `admin`.
- **Request Body:**
```json
{
  "revised_draft_text": "Updated proposal text customized by sales director...",
  "notes": "Adjusted implementation SLA to 30 days."
}
```
- **Responses:**
  - `200 OK`: `{"status": "MODIFIED", "task_id": "task-hitl-001"}`

---

### Group 5: Accounts & Contacts (CRM Dossiers)

#### `GET /api/v1/accounts`
- **Description:** Browse CRM enterprise accounts with pagination, tier filters, and ARR range.
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Query Parameters:**
  - `page`: Integer (default 1)
  - `size`: Integer (default 20)
  - `tier`: String (optional: `TIER_1_ENTERPRISE`, `TIER_2_GROWTH`, `TIER_3_STANDARD`)
- **Responses:**
  - `200 OK`: Paginated account collection.

#### `GET /api/v1/accounts/{id}`
- **Description:** Retrieve full account dossier including primary contact, ARR, tier, and linked interaction history.
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Responses:**
  - `200 OK`: Detailed account dossier.
  - `404 Not Found`: Account ID not found.

#### `GET /api/v1/accounts/{id}/contacts`
- **Description:** Retrieve contacts affiliated with an enterprise account.
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Responses:**
  - `200 OK`: Array of Contact records.

#### `GET /api/v1/contacts`
- **Description:** Search and filter CRM contact records by email domain, title, or name.
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Responses:**
  - `200 OK`: Array of Contact records.

---

### Group 6: Knowledge Base & RAG Ingest

#### `POST /api/v1/knowledge/upload`
- **Description:** Ingest enterprise PDF or Markdown knowledge documents. Validates file size ($\le 10$ MB), content MIME type, computes SHA-256 digest, and executes hybrid chunking (`F6`, `N7`).
- **RBAC:** `admin` strictly.
- **Content-Type:** `multipart/form-data`
- **Form Data:**
  - `file`: UploadFile (PDF or Markdown)
  - `doc_id`: String (e.g. `compliance_soc2_2026`)
  - `title`: String (e.g. `TechOps Corp SOC-2 Type II Audit Report`)
- **Responses:**
  - `201 Created`: `{"document_id": "uuid", "doc_id": "...", "chunks_created": 24, "sha256": "..."}`
  - `400 Bad Request`: Invalid file format or size exceeded.
  - `403 Forbidden`: Non-admin role.

#### `GET /api/v1/knowledge`
- **Description:** List indexed knowledge documents, chunk counts, and retrieval hash digests.
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Responses:**
  - `200 OK`: Array of knowledge documents.

#### `DELETE /api/v1/knowledge/{id}`
- **Description:** Purge knowledge document and cascade delete all associated chunks and vector embeddings.
- **RBAC:** `admin` strictly.
- **Responses:**
  - `200 OK`: `{"deleted": true, "document_id": "uuid"}`
  - `403 Forbidden`: Non-admin role.

---

### Group 7: DevOps & Autonomous Deployment Guardrails

#### `POST /api/v1/devops/telemetry`
- **Description:** Ingests CI/CD pipeline telemetry, pytest failure logs, or Terraform plan JSON for AI root-cause analysis.
- **RBAC:** `operator`, `admin`.
- **Request Body:**
```json
{
  "pipeline_id": "gh-actions-run-849201",
  "commit_sha": "a1b2c3d4e5f6...",
  "branch": "main",
  "telemetry_type": "TERRAFORM_PLAN",
  "raw_log_content": "Plan: 4 to add, 1 to change, 1 to destroy..."
}
```
- **Responses:**
  - `200 OK`: Root-cause summary, risk score, and human sign-off requirement status.

#### `POST /api/v1/devops/plans/{id}/approve`
- **Description:** Gated human sign-off approving production infrastructure deployment after AI plan analysis.
- **RBAC:** `admin`, `operator`.
- **Responses:**
  - `200 OK`: `{"status": "APPROVED", "plan_id": "...", "authorized_at": "..."}`

---

### Group 8: Audit Logging & Observability

#### `GET /api/v1/audit/logs`
- **Description:** Query immutable, append-only execution audit logs filtered by `trace_id`, `task_id`, actor, or date range (`N5`).
- **RBAC:** `viewer`, `sdr`, `operator`, `admin`.
- **Query Parameters:**
  - `trace_id`: String (optional)
  - `task_id`: String (optional)
  - `actor`: String (optional)
  - `skip`: Integer (default 0)
  - `limit`: Integer (default 50, max 200)
- **Responses:**
  - `200 OK`: Paginated list of immutable `ExecutionAuditLog` entries.
