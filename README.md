<div align="center">

# NEXORA — The Autonomous Enterprise Operating System

**An intelligent workforce engineered to reason, coordinate, and execute at scale.**

[![Live Demo](https://img.shields.io/badge/live%20demo-vercel%20production-0EA5E9?style=for-the-badge&logo=vercel&logoColor=white)](https://nexora-enterprise-os-mu.vercel.app)
[![Tests](https://img.shields.io/badge/tests-478%20passed-16A34A?style=for-the-badge)](tests/)
[![Coverage](https://img.shields.io/badge/coverage-92.3%25-2563EB?style=for-the-badge)](tests/)
[![Eval CI](https://img.shields.io/badge/eval%20thresholds-6%2F6%20passing-7C3AED?style=for-the-badge)](tests/evaluation/evaluate.py)
[![Roadmap](https://img.shields.io/badge/roadmap-63%2F63%20(100%25)-059669?style=for-the-badge)](TASKS.md)

**[Launch Live Frontend OCC & Landing Page →](https://nexora-enterprise-os-mu.vercel.app)**

</div>

---

## System Architecture

<p align="center">
  <img src="docs/assets/nexora-architecture.svg" alt="NEXORA Detailed Architecture Diagram" width="100%" />
</p>

---

## Overview

**NEXORA** is a production-grade autonomous enterprise operations and agentic DevOps platform built with **FastAPI**, **LangGraph (12 specialist nodes)**, **Hybrid RAG (BM25 + pgvector + RRF)**, **4-scope Enterprise Memory**, **Next.js 15 Operations Control Center (OCC)**, and **Multi-Cloud Terraform CI/CD**.

It operates across two unified autonomous execution loops while enforcing strict deterministic governance — LLMs never perform financial math or bypass human approval gates.

### Dual Operating Loops

| Loop | End-to-End Flow | Governance Guardrail |
|---|---|---|
| **A. Autonomous Business Operations** | Inbound Email (`HTTP 202`) → Prompt Guardrails & Spam Filter → Tavily Research + Salesforce CRM + Hybrid RAG (`[DocID:Section]`) → Pure-Python ICP Scoring → Grounded Drafting + PDF Briefing → Deterministic HITL Gate → Email, Calendar & CRM Dispatch → 4-Scope Memory & Immutable Audit | Mandatory human approval (`operator`/`admin`) if **ACV > $25,000**, custom discount requested, `FRUSTRATED` sentiment, `P1_CRITICAL` urgency, confidence `< 0.90`, or `KNOWLEDGE_GAP` |
| **B. Agentic DevOps Platform** | Git Push / PR → GitHub Actions (`ruff`, `mypy`, `pytest`, `make eval`, `make demo`) → Non-Root Multi-Stage Docker Build & GHCR Push → Multi-Cloud Terraform Plan (`AWS` / `Azure` / `GCP`) → Autonomous Deployment Agent Risk Audit & Log RCA → Human-Approved Production Rollout | Autonomous Deployment Agent runs strictly in **plan/recommendation mode**; production `terraform apply` requires explicit human approval (`environment: production` + RBAC) |

---

## Key Engineering Highlights

- **Deterministic Triad & Zero LLM Math (`agents/rules.py`):** Lead ICP scoring ($S = 0.35 C_{\text{size}} + 0.25 C_{\text{role}} + 0.25 C_{\text{need}} + 0.15 C_{\text{domain}}$), tier classification (`TIER_1_ENTERPRISE`, `TIER_2_MIDMARKET`, `TIER_3_SELFSERVE`, `UNQUALIFIED`), and ACV thresholds execute in pure Python using exact `Decimal` (`NUMERIC(12,2)`) precision.
- **Citation-Grounded Hybrid RAG (`rag/`):** Combines dense vector similarity (`pgvector` / `InMemoryVectorStore`) with sparse BM25 via Reciprocal Rank Fusion ($k=60$) and deterministic reranking. Every factual claim must cite `[DocID:Section]`; low similarity triggers `KNOWLEDGE_GAP` and blocks ungrounded claims.
- **Security & Prompt Injection Defense (`backend/app/core/guardrails.py`):** All untrusted inbound text is scanned, neutralized against delimiter breakouts, and wrapped in `<untrusted_inbound_data>`. PII (emails, phone numbers) and leaked secrets are masked in logs and SSE streams.
- **4-Role RBAC & Anti-Replay HITL (`backend/app/api/approvals.py`):** JWT-authenticated routes enforce `viewer`, `sdr`, `operator`, and `admin` permissions. HITL queue items enforce one-time state transitions (`409 Conflict` on replay) and auto-expire after `HITL_EXPIRY_HOURS` (48 h) with append-only `execution_audit_logs`.
- **Operations Control Center (`frontend/`):** Next.js 15 App Router UI (`:3001`) featuring live 2s status polling, authenticated SSE event timeline with latency bars & clickable citation chips, split-pane HITL approval workbench, CRM account/contact dossiers, and an admin-gated `.md`/`.txt`/`.pdf` knowledge upload dropzone.
- **100% Offline Verification:** Runs the entire 478-test suite, 6-metric CI evaluation harness, and 12-node canonical enterprise demo with zero external API keys (`LLM_PROVIDER=fake`, `VECTOR_STORE=memory`, SQLite, `fakeredis`, mock MCP adapters).

---

## CI Evaluation Scorecard (`CLAUDE.md §3.3`)

Run `make eval` (`python3 -m tests.evaluation.evaluate`) to verify all 6 CI regression gates over [`tests/evaluation/datasets/eval_cases.json`](tests/evaluation/datasets/eval_cases.json):

| Metric | CI Threshold | Observed Offline | Status |
|---|---:|---:|:---:|
| Intent classification accuracy | `≥ 0.95` | `1.0000` | PASS |
| ICP tier assignment accuracy | `≥ 0.90` | `1.0000` | PASS |
| Knowledge citation groundedness | `= 1.00` | `1.0000` | PASS |
| HITL gate recall (no missed escalation) | `= 1.00` | `1.0000` | PASS |
| Hallucination / false claim rate | `≤ 0.01` | `0.0000` | PASS |
| Response relevance (judge) | `≥ 0.80` | `0.9917` | PASS |

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend OCC** | Next.js 15 (App Router, Standalone), React 19, TypeScript, Tailwind CSS, Lucide Icons |
| **API Gateway** | FastAPI, Pydantic v2, SQLAlchemy 2.0 Async, JWT + bcrypt RBAC, SSE Streaming |
| **Agent Orchestrator** | LangGraph `StateGraph(AgentState)`, 12 Specialist Nodes, `RedisSaver` Checkpointer |
| **AI & RAG** | 8-Provider LLM Factory (`openai`, `anthropic`, `google`, `azure`, `mistral`, `groq`, `ollama`, `fake`), BM25 + pgvector + RRF |
| **Data & Memory** | PostgreSQL 16 + `pgvector`, Supabase RLS Policies, Redis 7, 4-Scope Memory Service |
| **DevOps & Delivery** | Multi-Stage Non-Root Dockerfiles, Docker Compose, GitHub Actions CI/CD, Terraform (`AWS` / `Azure` / `GCP`), Autonomous Deployment Agent |

---

## Quick Start

### 1. Deploy Frontend OCC to Vercel (One-Click)

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Flokesh-repaka%2Fnexora-enterprise-os&root-directory=frontend&project-name=nexora-enterprise-os)

Or deploy via the Vercel CLI from the `frontend/` directory:

```bash
cd frontend && npx vercel --prod
```

> **Landing Page & Control Center:** Opening `/` serves the full-screen NEXORA enterprise landing page (hero KPIs, 5-stage pipeline, dark architecture blueprint, and 6/6 CI evaluation scorecard). Click **Launch Control Center →** to enter `/workflows`, `/approvals`, `/accounts`, and `/knowledge`.

### 2. Local Offline Setup & Verification (Zero API Keys Required)

```bash
# 1. Initialize .env and install Python dependencies
make setup

# 2. Run the canonical 12-node TechOps Corp enterprise demo offline
make demo

# 3. Run the 6-metric CI evaluation harness
make eval

# 4. Run the full offline test suite (478 tests, 92.3% coverage)
make test
```

### 2. Run Backend + Frontend Locally

```bash
# Terminal 1 — FastAPI API Gateway (:8000, Swagger at /docs)
make backend

# Terminal 2 — Next.js 15 Operations Control Center (:3001)
make frontend
```

### 3. Run the Full Multi-Service Stack with Docker Compose

```bash
docker compose up --build
```

Services started:
- **Frontend OCC:** `http://localhost:3001`
- **FastAPI Backend & OpenAPI Docs:** `http://localhost:8000/docs`
- **PostgreSQL 16 + pgvector:** `localhost:5432`
- **Redis 7:** `localhost:6379`

---

## Project Structure

```text
nexora-enterprise-os/
├── agents/                     # LangGraph StateGraph, 12 specialist nodes, pure-Python rules.py
├── backend/
│   ├── Dockerfile              # Multi-stage non-root Python 3.12 runtime (:8000)
│   └── app/
│       ├── api/                # REST & SSE routers (auth, inbound, workflows, approvals, accounts, knowledge, devops)
│       ├── core/               # Settings, 8-provider LLM factory, JWT/RBAC, guardrails, observability, Redis
│       ├── middleware/         # RequestContext (X-Request-ID/X-Trace-Id), RateLimit, Append-Only Audit
│       ├── models/             # SQLAlchemy 2.0 async models
│       ├── repositories/       # Async repository layer (strict session isolation)
│       ├── schemas/            # Pydantic v2 request/response contracts
│       └── services/           # ApprovalService (anti-replay + 48h N9 expiry sweep)
├── deploy/                     # Autonomous Deployment Agent (Terraform plan RCA, log analysis, rollback gate)
├── frontend/
│   ├── Dockerfile              # 3-stage non-root Node 22 standalone build (:3001)
│   └── src/                    # Next.js 15 App Router OCC, typed API client, SSE tracer, HITL split-pane
├── rag/                        # Parser (.md/.txt/.pdf), semantic chunker, BM25 + vector HybridRetriever
├── memory/                     # 4-scope MemoryService, RedisSaver checkpointer, OrgFactsLoader
├── integrations/               # MCP tool protocols & offline mocks (Salesforce, Calendar, Tavily, Email)
├── database/                   # PostgreSQL 16 schema.sql, Alembic migrations, Supabase RLS policies, seed.py
├── terraform/                  # Multi-cloud IaC roots with remote state locking (aws/, azure/, gcp/)
├── .github/workflows/ci-cd.yml # 6-stage CI/CD pipeline with manual production environment gate
├── scripts/demo.py             # Canonical 12-node offline CLI demonstration runner
├── tests/                      # 478 offline unit, API, integration & evaluation tests
├── docker-compose.yml          # Full multi-service stack (Postgres+pgvector, Redis, FastAPI, Next.js)
└── docs/                       # Architecture specs, API_CONTRACT.md, TEST_CASES.md, MEMORY.md, assets/
```

---

## Documentation Index

- **Architecture & Spec:** [`CLAUDE.md`](CLAUDE.md) · [`GEMINI.md`](GEMINI.md)
- **API Contract (All 8 Groups):** [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md)
- **Roadmap & Task Ledger (63/63):** [`TASKS.md`](TASKS.md)
- **Test Case Ledger:** [`docs/TEST_CASES.md`](docs/TEST_CASES.md)
- **Honest Memory & Verification Status:** [`docs/MEMORY.md`](docs/MEMORY.md)

---

## License

Built for **TechOps Corp / NEXORA**. See repository documentation for enterprise governance and deployment guidelines.
