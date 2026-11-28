# FUNCTIONAL REQUIREMENTS DOCUMENT (FRD / SRS)

**System Name:** Autonomous Business Operations Agent & Platform  
**Document Reference:** FRD-OPS-AUTO-2026-V1.0  
**Document Owner:** Lead Systems Analyst & Technical Product Manager  
**Target Audience:** Software Engineers, AI Engineers, QA Engineers, System Architects  
**Status:** Approved for Implementation  
**Version:** 1.0  
**Date:** November 2026  

---

## 1. Purpose and System Overview

### 1.1 Purpose
This Functional Requirements Document (FRD) / Software Requirements Specification (SRS) defines the precise, testable functional behavior, interfaces, validation rules, data schemas, non-functional performance envelopes, and failure modes for the **Autonomous Business Operations Agent**.

### 1.2 System Overview
The system acts as an autonomous digital operations employee that listens to business events (primarily inbound emails), coordinates a network of specialized agents under a centralized supervisor, interacts with external and internal systems via typed tools and Model Context Protocol (MCP), manages multi-tiered memory, and presents an interactive Operations Control Center for human governance and monitoring.

```
+---------------------------------------------------------------------------------------------------+
|                                  FUNCTIONAL SYSTEM BOUNDARY                                       |
|                                                                                                   |
|  [Inbound Channels] ──► [Channel Ingestion & Validation Gateway]                                  |
|                                         │                                                         |
|                                         ▼                                                         |
|                          [Business Operations Supervisor]                                         |
|                                         │                                                         |
|        ┌───────────────┬────────────────┼───────────────┬────────────────┐                        |
|        ▼               ▼                ▼               ▼                ▼                        |
|   [Email Agent]  [Research Agent]  [CRM Agent]  [Knowledge Agent] [Calendar Agent]                |
|        │               │                │               │                │                        |
|        └───────────────┴────────────────┼───────────────┴────────────────┘                        |
|                                         ▼                                                         |
|                 [Tool Execution & MCP Integration Broker]                                         |
|                                         │                                                         |
|        ┌────────────────┬───────────────┴───────────────┬────────────────┐                        |
|        ▼                ▼                               ▼                ▼                        |
|   (External Web)   (Salesforce CRM)            (Internal Knowledge) (Google Calendar)             |
|                                                                                                   |
|  [Memory Engine: Working State | Semantic Vector | Episodic History | Long-Term Account Dossier]  |
|                                                                                                   |
|  [Operations Control Center: Real-time UI | HITL Approval Queue | Audit Event Store]              |
+---------------------------------------------------------------------------------------------------+
```

---

## 2. Functional Requirements (Categorized with Unique IDs)

### 2.1 Inbound Communication & Triage (FR-COM)
* **FR-COM-01 (Email Polling & Webhook Handling):** The system shall ingest inbound emails via IMAP/Gmail API webhooks within $\le 5$ seconds of delivery.
* **FR-COM-02 (Message Parsing & Normalization):** The system shall extract sender email, sender display name, corporate domain, subject line, body text, plain-text conversion of HTML, and attachment metadata.
* **FR-COM-03 (Intent Categorization):** The system shall categorize the inquiry into one of five mutually exclusive classes: `NEW_SALES_LEAD`, `EXISTING_CUSTOMER_SUPPORT`, `PARTNERSHIP`, `VENDOR_SOLICITATION`, or `SPAM_IRRELEVANT` with a confidence score $\in [0.00, 1.00]$.
* **FR-COM-04 (Spam & Auto-Discard):** Inquiries categorized as `SPAM_IRRELEVANT` with confidence $\ge 0.95$ shall be archived immediately with an audit log entry; no downstream agents shall be invoked.
* **FR-COM-05 (Urgency & Sentiment Extraction):** The system shall evaluate emotional valence (`POSITIVE`, `NEUTRAL`, `NEGATIVE`, `FRUSTRATED`) and urgency level (`P1_CRITICAL`, `P2_HIGH`, `P3_STANDARD`).

### 2.2 Prospect & Market Research (FR-RES)
* **FR-RES-01 (Domain Extraction & Validation):** The system shall extract the corporate domain from the sender’s email address, excluding free public email domains (e.g., `gmail.com`, `yahoo.com`, `hotmail.com`).
* **FR-RES-02 (External Firmographic Enrichment):** The Research Agent shall query verified external search/MCP tools to retrieve: company legal name, employee count range, industry category, headquarters location, and funding status.
* **FR-RES-03 (Synthesis & Caching):** The enriched research dossier shall be synthesized into a structured JSON payload and cached in the working memory to prevent duplicate external API calls during the same execution session.

### 2.3 Internal Knowledge & Semantic Retrieval (FR-KNOW)
* **FR-KNOW-01 (Agentic Query Formulation):** The Knowledge Agent shall decompose customer inquiries into specific semantic search queries targeting internal technical documentation, pricing matrices, and FAQ stores.
* **FR-KNOW-02 (Hybrid Semantic & Keyword Search):** The system shall execute hybrid retrieval (dense vector embeddings + sparse BM25 keyword matching) over verified corporate documents.
* **FR-KNOW-03 (Strict Citation Grounding):** Every synthesized factual assertion regarding product capabilities, compliance, or pricing must contain a reference citation `[DocID:Page/Section]`. If no relevant context is retrieved with similarity $\ge 0.75$, the agent shall emit a `KNOWLEDGE_GAP` flag.

### 2.4 Customer Relationship Management (FR-CRM)
* **FR-CRM-01 (Lead/Contact Deduplication):** The CRM Agent shall query the CRM by email address and domain. If an existing Contact or Lead exists, its ID, Owner ID, and lifecycle stage shall be loaded into working memory.
* **FR-CRM-02 (Automated Lead Creation):** If no matching record is found, the system shall create a new `Lead` object containing enriched company name, contact title, lead source (`Inbound Email`), and calculated qualification score.
* **FR-CRM-03 (Activity Timeline Logging):** The system shall append an `EmailMessage` and `Task` record to the CRM object documenting the incoming message, research summary, draft reply, and current operational stage.

### 2.5 Lead Qualification & Scoring (FR-QUAL)
* **FR-QUAL-01 (Deterministic ICP Evaluation):** The system shall evaluate the prospect against the corporate ICP formula (detailed in Section 3.1) and assign an integer score $\in [0, 100]$.
* **FR-QUAL-02 (Tier Classification):** Leads shall be classified into operational tiers:
  * `TIER_1_ENTERPRISE`: Score $\ge 80$ OR employee count $> 500$.
  * `TIER_2_MIDMARKET`: Score $50 - 79$ AND employee count $50 - 500$.
  * `TIER_3_SELFSERVE`: Score $< 50$ OR employee count $< 50$.
* **FR-QUAL-03 (Routing Assignment):** Tier 1 leads shall be assigned to Enterprise Account Executives based on round-robin territory rules. Tier 2 leads shall be assigned to Commercial AEs. Tier 3 leads shall be routed to the automated self-serve sequence.

### 2.6 Calendar Negotiation & Scheduling (FR-CAL)
* **FR-CAL-01 (Free/Busy Availability Query):** The Calendar Agent shall query the assigned sales rep's calendar for open 30-minute slots over the subsequent 5 business days, filtering out existing events, focus blocks, and outside-working-hours slots (09:00 - 17:00 rep local time).
* **FR-CAL-02 (Timezone Normalization):** Meeting slots offered to the prospect must be expressed in the prospect's detected local timezone (inferred from domain, location, or inquiry text).
* **FR-CAL-03 (Direct Invitation Booking):** When a prospect confirms a proposed slot, the Calendar Agent shall generate a calendar event, provision a dynamic Google Meet / Zoom URL, and dispatch the invitation.

### 2.7 Human-in-the-Loop Governance & Escalation (FR-GOV)
* **FR-GOV-01 (Deterministic Interception Triggers):** The Supervisor must halt autonomous dispatch and route the workflow to the Operations Control Center Approval Queue if any of the following evaluate to `TRUE`:
  1. `inquiry.estimated_deal_value > $25,000`
  2. `inquiry.contains_custom_discount_request == TRUE`
  3. `inquiry.sentiment == 'FRUSTRATED' OR inquiry.urgency == 'P1_CRITICAL'`
  4. `agent_response.confidence_score < 0.90`
  5. `agent_response.contains_knowledge_gap == TRUE`
* **FR-GOV-02 (One-Click Approval / Edit / Reject):** The Operations Control Center API shall expose endpoints `/api/v1/approvals/{task_id}/approve`, `/api/v1/approvals/{task_id}/modify`, and `/api/v1/approvals/{task_id}/reject`.
* **FR-GOV-03 (Human Action Execution):** Upon human approval or modification, the Supervisor shall resume execution at the exact state checkpoint and dispatch the communication.

### 2.8 Memory Management & State Persistence (FR-MEM)
* **FR-MEM-01 (Working State Persistence):** LangGraph execution state must be checkpointed to Redis after every agent node transition. In the event of system restart or node failure, the execution shall resume from the latest saved checkpoint.
* **FR-MEM-02 (Episodic Memory Logging):** Upon task completion, the system shall record an episodic memory object into PostgreSQL containing: `conversation_id`, `inquiry_summary`, `actions_taken`, `human_edits_applied`, and `outcome`.
* **FR-MEM-03 (Long-Term Account Memory):** An account dossier entity in PostgreSQL/Vector DB must maintain rolling customer interaction notes, agreed constraints, preferred technical stack, and relationship history.

---

## 3. Business Rules and Validations

### 3.1 ICP Lead Qualification Formula
The qualification score ($S$) is calculated as follows:

$$S = W_{\text{size}} \cdot C_{\text{size}} + W_{\text{role}} \cdot C_{\text{role}} + W_{\text{need}} \cdot C_{\text{need}} + W_{\text{domain}} \cdot C_{\text{domain}}$$

Where weights and criteria scores are bounded as:
* $W_{\text{size}} = 0.35$: Company Headcount ($>500 \implies 100$, $100-500 \implies 80$, $20-99 \implies 40$, $<20 \implies 10$)
* $W_{\text{role}} = 0.25$: Decision-Maker Seniority (C-Level / VP $\implies 100$, Director $\implies 80$, Manager $\implies 50$, Individual Contributor $\implies 20$)
* $W_{\text{need}} = 0.25$: Explicit Project Budget/Timeline mentioned $\implies 100$; Clear use-case mentioned $\implies 70$; Generic inquiry $\implies 30$
* $W_{\text{domain}} = 0.15$: Legitimate corporate domain with SSL & active site $\implies 100$; Unknown domain $\implies 0$

### 3.2 Automated Dispatch Gate Rules
```
IF (Lead_Tier == 'TIER_1_ENTERPRISE') AND (Estimated_ACV > $25000):
    ACTION = ROUTE_TO_HITL_QUEUE
ELSE IF (Custom_Discount_Requested == TRUE):
    ACTION = ROUTE_TO_HITL_QUEUE
ELSE IF (Knowledge_Confidence < 0.90) OR (Factual_Claims_Unverified == TRUE):
    ACTION = ROUTE_TO_HITL_QUEUE
ELSE:
    ACTION = DISPATCH_AUTONOMOUSLY
```

---

## 4. Use Cases and Detailed Flows

### 4.1 Use Case UC-01: End-to-End Autonomous Processing of Tier-2 Inbound Lead

* **Primary Actor:** Inbound Prospect (`client@acmesoftware.com`)
* **Secondary Actors:** AI Digital Operations Employee, Assigned AE
* **Preconditions:** System email webhook is active; knowledge vectors are indexed; CRM API token is valid.
* **Postconditions:** Lead created in CRM; response email dispatched; meeting slots proposed; task logged.

```
[Prospect]               [Supervisor]             [Agents & Tools]           [Assigned AE]
    │                          │                          │                        │
    │── 1. Inbound Email ────►│                          │                        │
    │                          │── 2. Parse & Triage ────►│                        │
    │                          │   (Intent: NEW_SALES)    │                        │
    │                          │                          │                        │
    │                          │── 3. Parallel Tasks ────►│ (Research + Knowledge) │
    │                          │                          │                        │
    │                          │◄─ 4. Return Dossier ─────│                        │
    │                          │   (Score: 68, Tier 2)    │                        │
    │                          │                          │                        │
    │                          │── 5. Generate Draft ────►│ (Draft Reply + Slots)  │
    │                          │                          │                        │
    │                          │── 6. Check Policy ──────►│ (Confidence 94% >= 90%)│
    │                          │   (No HITL required)     │                        │
    │                          │                          │                        │
    │                          │── 7. Dispatch Email ────►│                        │
    │◄── 8. Formatted Reply ───│                          │                        │
    │                          │                          │                        │
    │                          │── 9. Sync CRM & Task ───►│ (Salesforce Record)    │
    │                          │                          │                        │
    │                          │──────────────────────────┼───────────────────────►│ 10. Slack/Email Alert
    │                          │                          │                        │     (Meeting Lead)
```

### 4.2 Use Case UC-02: Human-in-the-Loop Interception and Modification

* **Trigger:** Prospect requests custom enterprise discount for 1,200 seats.
* **Flow:**
  1. Supervisor identifies `Custom_Discount_Requested == TRUE`.
  2. Supervisor pauses autonomous graph execution and generates a durable state token `task_uuid_9872`.
  3. System inserts record into `hitl_approval_queue` table with status `PENDING`.
  4. Real-time WebSocket pushes review item to Operations Control Center.
  5. Operator Sarah opens draft, views highlighted discount request and recommended fallback language.
  6. Operator amends paragraph 2 and clicks **"Approve"**.
  7. Supervisor resumes graph with amended text, dispatches email to prospect, and updates CRM status to `Escalated_Approved`.

---

## 5. Data Requirements and Schemas

### 5.1 Inbound Inquiry Entity
```json
{
  "inquiry_id": "uuid-v4",
  "timestamp": "2026-11-28T18:30:00Z",
  "source_channel": "email",
  "sender": {
    "name": "Jane Doe",
    "email": "jdoe@megacorp.com",
    "domain": "megacorp.com"
  },
  "raw_content": {
    "subject": "Enterprise Architecture & Volume Pricing",
    "body_text": "We are looking to roll out across 800 seats...",
    "body_html": "<p>We are looking...</p>"
  },
  "extracted_metadata": {
    "intent": "NEW_SALES_LEAD",
    "urgency": "P2_HIGH",
    "sentiment": "POSITIVE",
    "confidence": 0.96
  }
}
```

### 5.2 Lead Qualification Dossier Entity
```json
{
  "dossier_id": "uuid-v4",
  "inquiry_id": "uuid-v4",
  "company_intelligence": {
    "legal_name": "MegaCorp Technologies Inc.",
    "headcount_range": "500-1000",
    "industry": "FinTech / Enterprise Software",
    "headquarters": "New York, USA",
    "verified_website": "https://megacorp.com"
  },
  "icp_scoring": {
    "total_score": 88,
    "tier": "TIER_1_ENTERPRISE",
    "component_scores": {
      "company_size": 100,
      "seniority": 80,
      "need_clarity": 90,
      "domain_validity": 100
    }
  },
  "routing": {
    "assigned_rep_id": "user_ae_marcus_104",
    "territory": "NAM_EAST"
  }
}
```

---

## 6. Interfaces and External Integrations

| Integration Partner | Protocol / Format | Authentication | Primary Operations |
| :--- | :--- | :--- | :--- |
| **Email Gateway** | IMAP / SMTP & Gmail REST API | OAuth2.0 / App Secret | Polling inbox, webhooks, sending outbound signed emails via DKIM/SPF. |
| **Salesforce CRM** | REST / Bulk API v58.0 | OAuth2.0 JWT Bearer | `GET /services/data/v58.0/sobjects/Lead`, `POST Contact`, `POST Task`, `PATCH Opportunity`. |
| **Google Calendar** | Google Calendar API v3 | Service Account / OAuth | `GET freeBusy`, `POST events.insert`, conference data generation. |
| **Vector DB (Knowledge)**| gRPC / REST (Qdrant / pgvector) | API Key / VPC Private | Vector similarity query, semantic filtering by document collection. |
| **External Research (MCP)**| Model Context Protocol (MCP) | Bearer Token / Stdio | Structured queries to external company registries, Clearbit, Tavily. |

---

## 7. Non-Functional Requirements (NFRs)

* **NFR-PERF-01 (End-to-End Latency):** For autonomous flows (no HITL), total elapsed time from inbound email arrival to email dispatch shall be **$\le 180$ seconds** (P95) and **$\le 300$ seconds** (P99).
* **NFR-PERF-02 (Throughput Capacity):** The system shall sustain a minimum peak ingestion rate of **50 concurrent inquiries per minute** without dropped messages or database connection exhaustion.
* **NFR-AVAIL-01 (System Availability):** The core ingestion, supervisor, and control center services shall maintain **99.9% uptime** ($< 43.8$ minutes downtime/month), excluding scheduled maintenance.
* **NFR-SEC-01 (Data Encryption):** All data in transit must use TLS 1.3. All data at rest in PostgreSQL, Redis, and Vector DB must be encrypted using AES-256 with customer-managed keys.
* **NFR-SEC-02 (PII Masking):** Inbound prospect personal contact data (phone numbers, addresses) must be masked in general application logs and tracing platforms.
* **NFR-COMP-01 (Compliance):** The system must support right-to-be-forgotten deletion workflows within 48 hours to maintain full GDPR and CCPA compliance.

---

## 8. Error Handling and Resilience

```
+---------------------------------------------------------------------------------------------------+
|                                  FAILURE MODE RESILIENCE MATRIX                                   |
+---------------------+-------------------+---------------------+-----------------------------------+
| Failure Scenario    | Impact Level      | Immediate Action    | Recovery & Fallback Strategy      |
+---------------------+-------------------+---------------------+-----------------------------------+
| External Research   | Degraded          | Log timeout warning | Proceed with lead qualification   |
| API Timeout (>5s)   | Enrichment        | after 2 retries     | using email domain & body text;   |
|                     |                   |                     | flag dossier as "Partial Research"|
+---------------------+-------------------+---------------------+-----------------------------------+
| CRM API Rate Limit  | High              | Pause CRM writer    | Backoff with exponential jitter   |
| Exceeded (429)      | (Sync delay)      | queue for 30s       | (max 5 retries); persist payload  |
|                     |                   |                     | in Redis dead-letter queue (DLQ). |
+---------------------+-------------------+---------------------+-----------------------------------+
| LLM Provider        | Critical          | Immediate model     | Model Gateway switches to backup  |
| Outage (500/503)    | (Generation halt) | fallback            | provider (e.g., Claude -> GPT-4o  |
|                     |                   |                     | or Gemini); alerts on-call.       |
+---------------------+-------------------+---------------------+-----------------------------------+
| Malformed Tool Call | Medium            | Catch validation    | Provide schema error in prompt    |
| / Schema Error      | (Agent loop error)| exception           | and execute 1 self-correction step|
|                     |                   |                     | before escalating to supervisor.  |
+---------------------+-------------------+---------------------+-----------------------------------+
```

---

## 9. Requirements Traceability Matrix (BRD $\leftrightarrow$ PRD $\leftrightarrow$ FRD)

| BRD Requirement ID | PRD Feature / Story | FRD Functional Requirement ID | Test Case ID |
| :--- | :--- | :--- | :--- |
| **BR-COM-01** (Inquiry Ingestion) | US-COM-01 | **FR-COM-01, FR-COM-02** | TC-INGEST-01 |
| **BR-RES-01** (Company Research) | US-RES-01 | **FR-RES-01, FR-RES-02** | TC-RES-01 |
| **BR-KNOW-01** (Knowledge Grounding)| US-KNOW-01 | **FR-KNOW-01, FR-KNOW-02, FR-KNOW-03** | TC-KNOW-01 |
| **BR-CRM-01** (CRM Sync) | US-CRM-01 | **FR-CRM-01, FR-CRM-02, FR-CRM-03** | TC-CRM-01 |
| **BR-QUAL-01** (ICP Scoring) | US-QUAL-01 | **FR-QUAL-01, FR-QUAL-02** | TC-QUAL-01 |
| **BR-CAL-01** (Calendar Scheduling)| US-CAL-01 | **FR-CAL-01, FR-CAL-02, FR-CAL-03** | TC-CAL-01 |
| **BR-TSK-01** (Task & Follow-ups) | US-TSK-01 | **FR-TSK-01, FR-TSK-02** | TC-TSK-01 |
| **BR-GOV-01** (HITL Escalations) | US-UI-02 | **FR-GOV-01, FR-GOV-02, FR-GOV-03** | TC-GOV-01 |
| **BR-MEM-01** (Memory Architecture)| US-UI-03 | **FR-MEM-01, FR-MEM-02, FR-MEM-03** | TC-MEM-01 |
| **BR-OPS-01** (Control Center UI) | US-UI-01, US-UI-04 | **FR-OPS-01, FR-OPS-02** | TC-OPS-01 |
