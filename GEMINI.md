# GEMINI.md — TechOps Corp Workspace Rules

> Single source of truth for Antigravity (AGY) agentic workflows and developer guidelines.
> Canonical architecture, domain specifications, and data models: [CLAUDE.md](CLAUDE.md)
> Phase roadmap, implementation sub-tasks, and branch conventions: [TASKS.md](TASKS.md)

---

## 1. Dual Operating Modes

TechOps Corp platform operates across two unified autonomous execution loops:

### A. Autonomous Business Operations AI
Automates enterprise inbound inquiries end-to-end:
```
Inbound Email → Classify & Triage → External Research (Web/Tavily) + CRM Lookup (Salesforce) + RAG Knowledge (Hybrid BM25 + Vector)
  → ICP Lead Qualification → Grounded Response Drafting ([DocID:Section] Citations)
  → Deterministic Policy Gate (HITL Queue) → Dispatch Email + Calendar Booking + CRM Sync + Task Creation + Memory Persistence
```

### B. Agentic DevOps Platform
Automates CI/CD health, multi-cloud infrastructure, and production deployments:
```
Code Push / Pull Request → CI/CD Log Telemetry & Pytest Analysis → Multi-Cloud Terraform Impact (AWS/Azure/GCP)
  → Root Cause Analysis (RCA) on Failures → Gated Human-Approved Rollout → Post-Deployment Health Validation
```

---

## 2. Core Architectural & Layering Rules

1. **Strict Layer Boundary**:
   - `api → services → repositories → models`
   - Specialist nodes (`agents/`, `rag/`, `memory/`) depend only on `app.core` and `services`.
   - Never leak SQLAlchemy async sessions or database cursors into LangGraph state graphs.
2. **Deterministic Governance & HITL**:
   - The Human-in-the-Loop (HITL) gate is immutable: LLM decisions cannot bypass human approval.
   - Mandatory HITL triggers: Deal size > $25,000, discount requested, confidence score < 0.90, or prospect sentiment = FRUSTRATED.
3. **100% Offline Testing**:
   - Automated tests in `tests/` must run completely offline without external network or API dependencies.
   - Required environment: `LLM_PROVIDER=fake`, `VECTOR_STORE=memory`, mocked MCP adapters, SQLite, and `fakeredis`.
4. **Security & Data Sanitization**:
   - Inbound email text and external web research are untrusted inputs: always isolate, sanitize, and prevent prompt injection.
   - Mask all PII (emails, phone numbers) in logs, distributed traces, and audit events.
   - Enforce RBAC roles: `viewer`, `sdr`, `operator`, `admin` via `require_role`.
5. **Multi-Cloud Infrastructure Parity**:
   - Terraform modules must maintain feature parity across AWS, Azure, and GCP with remote state locking enabled.
   - Autonomous deployment tools run strictly in recommendation/plan mode; production apply requires explicit human sign-off.

---

## 3. Quick Routing & Command Table

| Intent | Skill / Action | Delegated Subagent | Model Tier |
|---|---|---|---|
| Plan complex workflow or node changes | `/plan` | `planner` | `pro` |
| Multi-agent LangGraph topology & ADRs | Architecture | `architect` | `pro` |
| Multi-cloud Terraform (AWS/Azure/GCP) & CI/CD | `/devops-check` | `devops-architect` | `pro` |
| Implement approved changes in backend/agents/UI | `/implement` | `implementer` | `flash` |
| Run offline pytest suites & assert citations | `/test` | `test-engineer` | `flash` |
| Audit git diff, prompt injection, and HITL gate | `/review` | `code-reviewer` | `flash` |
| Distill CI logs, pytest failures, or Terraform plans | Log Triage | `log-triage` | `flash_lite` |
| High-speed read-only codebase indexing & symbol navigation | Navigation | `explorer` | `flash_lite` |
| Audit token costs & subagent invocations | `/cost-report` | Local Inspection | — |

---

## 4. Subagent Reporting Protocol

All subagents operate under a standardized reporting contract:
> "Report every changed file, open issue, and failing test in full. Keep everything else concise. If turn limit is reached, list undone items. If blocked by a design ambiguity, halt and return the question in one sentence."
