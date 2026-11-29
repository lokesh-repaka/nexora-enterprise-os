# NEXORA — The Autonomous Enterprise Operating System

> *An intelligent workforce engineered to reason, coordinate, and execute at scale.*

---

## 🚀 Overview

**NEXORA** is a unified autonomous operations platform and agentic DevOps engine for modern enterprises. It eliminates fragmented automation tools and manual triage bottlenecks by deploying self-orchestrating AI agents capable of contextual reasoning, verifiable citation grounding, and strict deterministic governance.

---

## ⚡ Dual Operating Loops

### 1. Autonomous Business Operations
Automates cross-functional inbound enterprise inquiries from initial signal to CRM and calendar closure:
```
Inbound Email / Signal
  → Intake & Intent Classification
  → External Research (Tavily) + CRM Sync (Salesforce) + Hybrid RAG Retrieval (Qdrant + BM25)
  → Pure Python ICP Lead Qualification (Tier 1 / 2 / 3)
  → Citation-Grounded Response Drafting ([DocID:Section])
  → Deterministic Governance Gate (HITL Queue for ACV > $25K, sentiment, or low confidence)
  → Multi-Agent Dispatch (Email send + Calendar invite + CRM Lead/Opportunity update)
  → Episodic & Long-Term Memory Consolidation
```

### 2. Agentic DevOps Platform
Guards infrastructure health, deployment pipelines, and multi-cloud environments:
```
Git Push / Pull Request
  → CI/CD Log Telemetry & Pytest Root-Cause Analysis
  → Multi-Cloud Terraform Impact Review (AWS, Azure, GCP)
  → Risk Severity Assessment (Low / Medium / High / Critical)
  → Human-Approved Staging & Production Rollout Gate
  → Post-Deployment Health Verification & Remediation
```

---

## 🛡️ Core Architectural Principles

1. **Deterministic Triad & Zero LLM Math**:
   - All financial valuations, ICP qualification scoring ($S \in [0, 100]$), and approval thresholds run in pure Python in `agents/rules.py`.
   - Monetary values strictly enforce `Decimal` precision (never floating-point).
2. **Immutable Governance (Human-in-the-Loop)**:
   - High-stakes actions (deals > $25,000, custom discounts, customer frustration, infrastructure changes) require verified human approval (`operator` / `admin`).
   - Anti-replay protection prevents token replay attacks.
3. **Citation Grounding (Zero Hallucination)**:
   - Every factual claim cites exact document sources `[DocID:Section]`. Missing threshold similarity triggers `KNOWLEDGE_GAP`.
4. **100% Offline Testing**:
   - Complete local test execution with `LLM_PROVIDER=fake`, in-memory vector store, SQLite, and `fakeredis`.

---

## 📂 Project Structure

```
nexora/
├── backend/app/        # FastAPI Application, Routers, Middleware, Repositories, Schemas
├── agents/             # LangGraph StateGraph, 12 Specialist Agent Nodes, Policy Engine
├── rag/                # Hybrid Dense (Qdrant) + Sparse (BM25) Retrieval, Parser, Chunker
├── memory/             # 4 Scopes: Working (Redis), Semantic, Episodic, Long-Term
├── integrations/       # Model Context Protocol (MCP) Clients (Salesforce, Calendar, Email)
├── database/           # PostgreSQL 16 Schema, Alembic Migrations, Supabase RLS Policies
├── sample_data/        # Enterprise Accounts, Contacts, Org Facts, Catalogs, Rate Cards
├── tests/              # Offline Unit, API, and Integration Test Suites
└── docs/               # Architecture Specs, API Contract, Test Cases & Vulnerability Ledgers
```

---

## 🛠️ Quick Start

```bash
# Setup environment
make setup

# Run full test suite offline
make test

# Start backend server
make backend

# Run demonstration workflow
make demo
```
