# Task Execution Prompt: NEXORA — The Autonomous Enterprise Operating System
> *An intelligent workforce engineered to reason, coordinate, and execute at scale.*

You have access to the project's authoritative documentation: `TASKS.md`, `CLAUDE.md`, `GEMINI.md`, `.agents/rules/`, and architecture specifications in `docs/` (`HLD_*.md`, `LLD_*.md`, `PRD_*.md`, `BRD_*.md`, `FRD_*.md`).

**Current Status:** Next task to execute is **P9-9** (`document_generate node: Document Agent generates pre-meeting briefing packet (PDF) with prospect dossier + product highlights; store in object storage; attach URL to calendar invite` on branch `feature/agent-node-document-gen`). Review `TASKS.md` and execute it following the dual-persona workflow below. When all tasks across Phases 1 through 14 are complete, the platform is ready for end-to-end production verification and demonstration (`make demo`).

---

### Dual-Persona Execution Workflow (Author + Senior Code Reviewer)

This workflow incorporates the official **roadmap.sh Code Review Standard** and **Antigravity Governance**, enforcing a strict separation between **Author (Implementation)** and **Reviewer (Architectural Quality & Security Gate)** before any code is merged.

---

### 1. Requirements & Context Verification (Before Development)
* **Definition of Done (DoD):** Review the task definition, branch name, and acceptance criteria in `TASKS.md` and `CLAUDE.md`.
* **Layering Invariants (CLAUDE.md Section 4.2 & GEMINI.md):**
  - **Frontend / OCC (`frontend/`):** React 15 / Next.js / TypeScript / Tailwind CSS. Operations Control Center views, live execution streams, split-pane HITL review modals, and account dossiers. *Must not contain business logic or call cloud APIs directly.*
  - **API Gateway (`backend/app/api/`):** FastAPI routes, Pydantic v2 schemas, JWT authentication, `require_role()` RBAC guards, and `X-Request-ID` / `X-Trace-Id` middleware. *Must not contain agent routing logic or direct database mutations.*
  - **Agent Orchestrator (`agents/`):** LangGraph `StateGraph(AgentState)`, 12 specialist nodes, and RedisSaver checkpointer. *Must not perform arithmetic, execute raw SQL, or talk directly to the browser. Communicates strictly via typed `AgentState`.*
  - **Deterministic Policy & ICP Engine (`agents/rules.py`):** Pure Python deterministic math for ICP scoring ($S = 0.35 C_{\text{size}} + 0.25 C_{\text{role}} + 0.25 C_{\text{need}} + 0.15 C_{\text{domain}}$), territory routing, and HITL gate conditions. *Strictly zero LLM calls for math or approval bypass.*
  - **Knowledge & RAG Layer (`rag/`):** Hybrid dense vector (`pgvector`/`Qdrant`) + sparse BM25 + RRF fusion + reranker. *Every claim must cite `[DocID:Section]`. Must flag `KNOWLEDGE_GAP` when similarity threshold is not met.*
  - **External Integrations & MCP Broker (`integrations/`):** Model Context Protocol (MCP) clients for Salesforce CRM, Google Calendar, Tavily Search, and Email Gateway. *Must have mock protocols for 100% offline testing.*
  - **Memory Engine (`memory/`):** Four separated scopes: Working (Redis), Semantic (pgvector), Episodic (PostgreSQL session logs), and Long-Term (PostgreSQL account dossiers). *Must not leak cross-session data.*
  - **DevOps Engine (`deploy/`, `terraform/`, `.github/`):** Reusable Terraform modules across AWS, Azure, GCP with remote state locking. AI Deployment Agent analyzing plans and CI logs. *Must not have unrestricted production cloud credentials; production apply requires human approval.*
  - **Core & Security (`backend/app/core/`):** Settings (`pydantic-settings`), JWT auth, RBAC guards, input guardrails & PII masking, structured JSON logging with `trace_id`.
* **Pre-condition Check:** Ensure all predecessor tasks listed in `TASKS.md` are marked `Completed ✅`.
* **Branching:** Create and switch to the assigned feature branch from `TASKS.md` off `development`:
  ```bash
  git checkout development && git pull origin development
  git checkout -b feature/<branch-name>
  ```

---

### 2. Test-Driven Development (TDD) (Author Phase)
* **Failing Test First:** Write comprehensive unit or integration test cases under `tests/` before writing production code.
* **Strict Offline Isolation:** All unit tests must execute with zero external network or live cloud calls using offline mock flags:
  ```bash
  LLM_PROVIDER=fake VECTOR_STORE=memory GRAPH_STORE=memory pytest tests/<target_path> -v
  ```
* **Confirm Expected Failure:** Run tests first to verify they fail for the intended reason:
  ```bash
  pytest tests/<target_path> -v
  ```
* **The Deterministic Triad & ICP Responsibility:**
  - **Pure Python Math:** Lead ICP scoring ($S \in [0, 100]$), tier assignment, and deal threshold calculations must run in deterministic Python in `agents/rules.py`. **LLMs are strictly forbidden from executing arithmetic or qualification scoring.**
  - **Monetary Precision:** Always use `Decimal` or `NUMERIC(12,2)` — never native floating-point types for currency, deal valuations, or ACV thresholds.
  - **Golden Verification:**
    - **Business Scenario:** Verify that the canonical **TechOps Corp Enterprise Reference Scenario** reproduces exact values:
      - Inbound email from VP at 800-seat company asking for SOC-2, Okta SCIM, enterprise pricing.
      - Headcount > 500 ($C_{\text{size}}=100$), VP role ($C_{\text{role}}=80$), explicit need ($C_{\text{need}}=90$), valid domain ($C_{\text{domain}}=100$) $\implies$ ICP Score = `88` (`TIER_1_ENTERPRISE`).
      - Estimated ACV > `$25,000.00` $\implies$ triggers deterministic HITL queue.
      - Citations resolve to `[compliance:soc2_summary:scope]` and `[pricing:enterprise_rate_card:tier_3]`.
    - **DevOps Scenario:** Verify that the canonical **Autonomous Deployment Reference Scenario** evaluates a 4-resource change with 1 deletion risk, flags risk severity $\ge$ `MEDIUM`, and intercepts production `terraform apply` for human sign-off.
* **Verify Green:** Re-run pytest to verify all tests pass:
  ```bash
  pytest tests/<target_path> -v
  ```

---

### 3. Post-Development Self-Review (Author Phase)
*Before handing off code for review, the Author must perform self-inspection on the git diff:*
* **Diff Audit:** Run `git diff` to verify every change is minimal, intentional, and scoped strictly to the task.
* **Hygiene Check:**
  - Confirm zero dead code and no leftover `print()` statements (use `backend.app.core.logging` with `trace_id`).
  - Confirm zero hardcoded secrets or credentials (use `backend.app.core.config.get_settings()`).
  - Confirm all untrusted external text (inbound emails, web research, uploaded docs) passes through `backend.app.core.guardrails.GuardrailsSanitizer` and is wrapped in `<untrusted_inbound_data>...</untrusted_inbound_data>`.
  - Confirm test against `hostile_vendor_note.md` prompt injection attempt passes (flagged with `injection_risk: true`, zero effect on agent flow).
* **Automated Code Quality:** Execute project linters and type checkers:
  ```bash
  ruff check backend/ agents/ rag/ memory/ tests/
  ruff format --check backend/ agents/ rag/ memory/ tests/
  mypy backend/ agents/ rag/ memory/
  ```
  *(If frontend code was modified: `cd frontend && npm run lint && npm run type-check`)*

---

### 4. Rigorous Code Review & Adversarial Audit (Reviewer Persona)
*Adopt the persona of an objective **Senior Staff AI Architect & Lead Security Reviewer** for TechOps Corp. Conduct a structured audit of the git diff using the roadmap.sh review criteria:*

#### A. Review Dimensions:
1. **The Triad of Responsibility & Architectural Integrity:**
   - **Zero LLM Math:** Did any prompt or agent node attempt to compute ICP scores, qualification metrics, or financial deal valuations? *(Critical Blocker)*
   - **Layering Purity:** Did route handlers leak into service logic? Did LangGraph nodes attempt direct database I/O? Did `backend/app/core/` import `agents`?
   - **Audit Invariant:** Is `execution_audit_logs` strictly append-only? *(Zero `UPDATE` or `DELETE` statements allowed).*
2. **Logic, Precision & Canonical Reference Invariants:**
   - Are monetary values stored and calculated using `Decimal` / `NUMERIC(12,2)`?
   - Are edge cases handled: unknown email domain, missing headcount, negative customer sentiment, missing knowledge citations?
   - Does the canonical **TechOps Corp Reference Scenario** match with 100% precision?
3. **Security, HITL & Penetration Audit (CWE / Threat Modeling):**
   - **Prompt Injection Defense:** Is untrusted inbound email and research content sanitized and wrapped in `<untrusted_inbound_data>...</untrusted_inbound_data>` delimiters before LLM synthesis?
   - **Deterministic HITL Gates:** Are high-stakes actions gated by immutable rules in `agents/rules.py`?
     - Deal value > $25,000 $\implies$ Mandatory operator approval.
     - Custom discount requested $\implies$ Mandatory operator approval.
     - Customer sentiment = `FRUSTRATED` or urgency = `P1_CRITICAL` $\implies$ Mandatory operator approval.
     - LLM confidence score < 0.90 or `KNOWLEDGE_GAP` detected $\implies$ Mandatory operator approval.
     - Production infrastructure modification (`terraform apply`) $\implies$ Mandatory DevOps engineer approval.
   - **Anti-Replay Protection:** Does `hitl_approval_queue.task_id` enforce uniqueness and one-time state transitions (`PENDING` $\to$ `APPROVED`/`REJECTED`) to prevent token replay attacks?
   - **RBAC:** Are API routes protected by JWT validation and `require_role()` guards (`viewer`, `sdr`, `operator`, `admin`)?
   - **PII Masking:** Are personal emails and phone numbers masked in general application logs and distributed traces?
4. **Test Quality & Coverage:**
   - 100% coverage on `agents/rules.py`, `backend/app/core/guardrails.py`, and `backend/app/api/approvals.py`.
   - $\ge 80\%$ coverage across all other backend, agent, and RAG modules.
   - Zero live cloud/network dependencies in unit tests.

#### B. Review Output Format:
Emit a structured review scorecard with prioritized, actionable feedback:
* **`[BLOCKING]`**: Triad violations (LLM math/scoring), security vulnerabilities (HITL bypass, missing RBAC, unescaped injection), float currency, or missing offline tests. *(Must be resolved before merge)*
* **`[WARNING]`**: Sub-optimal database queries, missing `trace_id` propagation, or high cognitive complexity. *(Must be addressed or justified)*
* **`[NIT]`**: Minor docstring refinements, typing hints, or style polish. *(Non-blocking)*

---

### 5. Review Remediation & Verification Loop (Author Phase)
* **Address Findings:** Resolve all `[BLOCKING]` and `[WARNING]` items raised in the review scorecard.
* **Explain Fixes:** Document the specific code adjustments made for each item.
* **Zero Regressions:** Re-verify the full test suite and linters:
  ```bash
  ruff check backend/ agents/ tests/
  mypy backend/ agents/
  pytest tests/unit/ -v
  pytest tests/agents/ -v
  pytest --cov=backend/app --cov=agents --cov-fail-under=80
  ```

---

### 6. Housekeeping & Tracking
* **Test Ledger:** Update `docs/TEST_CASES.xlsx` (or `docs/TEST_CASES.md`) with any new test cases, IDs, and pass statuses.
* **Security Ledger:** Update `docs/SECURITY_VULNERABILITIES.xlsx` (or `docs/SECURITY_VULNERABILITIES.md`) with any audited findings, severity ratings, and remediation notes.
* **Task Tracker:** In `TASKS.md`, mark the task as `Completed ✅` and update the phase progress in percentage.
* **Cost & Token Audit:** Run the token governance tracker to verify context caching efficiency and subagent spend:
  ```bash
  python3 scripts/antigravity_usage/token_tracker.py
  ```
* **Git Hygiene:** Verify `.gitignore` ignores all local caches (`.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `.venv/`, `.terraform/`, `*.tfstate*`).
* **Honest Memory:** In `docs/MEMORY.md`, record the verified test counts and status under Honest Status.

---

### 7. GitHub PR & Terminal Merge (`gh`)
* **Atomic Commit:** Stage and commit changes using conventional commits (the Antigravity pre-commit hook will auto-validate with `ruff` and `mypy`):
  ```bash
  git add . && git commit -m "feat(<scope>): <concise description>"
  git push origin feature/<branch-name>
  ```
* **Create PR:** Open a Pull Request targeting `base: development` with the review scorecard included in the description:
  ```bash
  gh pr create --base development --title "feat(<scope>): <title>" --body "<summary_and_review_scorecard>"
  ```
* **Verify CI Status:** Ensure all GitHub Actions checks pass:
  ```bash
  gh pr checks
  ```
* **Terminal Merge:** Merge cleanly and delete the remote feature branch:
  ```bash
  gh pr merge --merge --delete-branch
  ```
* **Local Sync:** Switch back to `development` and pull the latest state:
  ```bash
  git checkout development && git pull origin development
  ```

---

### 8. Next Task Preparation
* Update `tasks_prompt.md` with the next task ID and title from `TASKS.md` so the next execution turn starts immediately without context re-parsing.
