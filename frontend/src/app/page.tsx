import Link from "next/link";
import {
  Activity,
  ArrowDown,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Cpu,
  Database,
  ExternalLink,
  GitBranch,
  Layers,
  Lock,
  Radio,
  Rocket,
  Shield,
  ShieldCheck,
  Sparkles,
  Zap,
} from "lucide-react";

const HERO_METRICS = [
  {
    label: "EVAL CI THRESHOLDS",
    value: "6 / 6 PASS",
    subtext: "100% HITL recall & groundedness",
    color: "text-cyan-400",
  },
  {
    label: "OFFLINE DEMO SLA",
    value: "< 10 s",
    subtext: "Full 12-node LangGraph trace",
    color: "text-emerald-400",
  },
  {
    label: "TEST COVERAGE",
    value: "92.3%",
    subtext: "478 offline tests passing",
    color: "text-blue-400",
  },
  {
    label: "AUDIT INTEGRITY",
    value: "100% WORM",
    subtext: "Append-only ledger + PII mask",
    color: "text-amber-400",
  },
];

const PIPELINE_STAGES = [
  {
    badge: "STAGE 01",
    badgeStyle: "border-cyan-500/30 bg-cyan-500/10 text-cyan-300",
    metric: "< 20ms",
    title: "Intake & Guardrails",
    description:
      "Auto-archives SPAM, isolates untrusted email bodies in <untrusted_inbound_data> containers, and extracts structured intent, urgency, and sentiment.",
    engine: "GuardrailsSanitizer + Email Agent",
  },
  {
    badge: "STAGE 02",
    badgeStyle: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
    metric: "MCP Async",
    title: "Research & CRM Sync",
    description:
      "Enriches prospects with live firmographics via Tavily Search and deduplicates Salesforce accounts & contacts while loading rolling account dossiers.",
    engine: "MCP Tool Broker (Replaceable)",
  },
  {
    badge: "STAGE 03",
    badgeStyle: "border-sky-500/30 bg-sky-500/10 text-sky-300",
    metric: "RRF k=60",
    title: "Hybrid RAG & Drafting",
    description:
      "Fuses dense pgvector search with sparse BM25 keyword retrieval, enforces [DocID:Section] citations, and generates a PDF executive briefing packet.",
    engine: "HybridRetriever + Document Agent",
  },
  {
    badge: "STAGE 04",
    badgeStyle: "border-indigo-500/30 bg-indigo-500/10 text-indigo-300",
    metric: "Zero LLM Math",
    title: "ICP & Policy Gate",
    description:
      "Computes deterministic ICP score S ∈ [0,100] and Decimal ACV in pure Python. Escalates ACV > $25k, discounts, FRUSTRATED sentiment, or gaps.",
    engine: "Pure Python agents/rules.py",
  },
  {
    badge: "STAGE 05",
    badgeStyle: "border-purple-500/30 bg-purple-500/10 text-purple-300",
    metric: "Redis Saver",
    title: "HITL Resume & Dispatch",
    description:
      "Checkpoints state before hitl_wait for split-pane operator sign-off, then dispatches email, books calendar invite, syncs CRM, and writes 4-scope memory.",
    engine: "LangGraph + RedisSaver + Audit",
  },
];

const BENCHMARK_BARS = [
  {
    label: "Intent Classification Accuracy (CI ≥ 0.95)",
    value: "100.0%",
    width: "w-full",
    barClass: "from-emerald-400 to-teal-400",
    textClass: "text-emerald-400",
  },
  {
    label: "ICP Tier Assignment Accuracy (CI ≥ 0.90)",
    value: "100.0%",
    width: "w-full",
    barClass: "from-sky-400 to-cyan-400",
    textClass: "text-sky-400",
  },
  {
    label: "Knowledge Citation Groundedness (CI = 1.00)",
    value: "100.0%",
    width: "w-full",
    barClass: "from-blue-400 to-indigo-400",
    textClass: "text-blue-400",
  },
  {
    label: "HITL Gate Recall — Zero Missed Escalations (CI = 1.00)",
    value: "100.0%",
    width: "w-full",
    barClass: "from-indigo-400 to-purple-400",
    textClass: "text-indigo-400",
  },
  {
    label: "Response Relevance Judge Score (CI ≥ 0.80)",
    value: "99.2%",
    width: "w-[99%]",
    barClass: "from-purple-400 to-fuchsia-400",
    textClass: "text-purple-400",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#050914] text-slate-100 selection:bg-cyan-500/30 selection:text-cyan-100">
      {/* Subtle top radial ambient glow */}
      <div className="pointer-events-none fixed inset-x-0 top-0 -z-10 h-[520px] bg-[radial-gradient(ellipse_at_top,_rgba(37,99,235,0.18),_rgba(5,9,20,0)_65%)]" />

      {/* Sticky Top Navbar */}
      <header className="sticky top-0 z-50 border-b border-slate-800/80 bg-[#050914]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-6 py-3.5">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-blue-500 to-indigo-600 shadow-lg shadow-blue-500/25">
              <Shield className="h-5 w-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-base font-extrabold tracking-tight text-white">
                  NEXORA
                </span>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-400">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  PRODUCTION LIVE
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                Autonomous Enterprise Operating System &amp; Agentic DevOps
              </p>
            </div>
          </Link>

          <nav className="hidden items-center gap-7 text-xs font-medium text-slate-300 lg:flex">
            <a href="#overview" className="transition hover:text-cyan-300">
              Overview
            </a>
            <a href="#pipeline" className="transition hover:text-cyan-300">
              5-Stage Pipeline
            </a>
            <a href="#architecture" className="transition hover:text-cyan-300">
              Architecture Blueprint
            </a>
            <a href="#benchmarks" className="transition hover:text-cyan-300">
              Benchmarks &amp; SLA
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <a
              href="https://github.com/lokesh-repaka/nexora-enterprise-os"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-slate-900/80 px-3.5 py-2 text-xs font-medium text-slate-200 transition hover:border-slate-500 hover:text-white"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              <span>GitHub</span>
            </a>
            <Link
              href="/workflows"
              className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 via-blue-500 to-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-blue-600/30 transition hover:brightness-110"
            >
              <Rocket className="h-3.5 w-3.5" />
              <span>Launch Control Center</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6">
        {/* ================= HERO SECTION ================= */}
        <section id="overview" className="pb-20 pt-16 text-center md:pt-24">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-950/40 px-4 py-1.5 text-xs font-medium text-cyan-300">
            <Zap className="h-3.5 w-3.5 text-cyan-400" />
            <span>
              12-Node LangGraph Engine · Deterministic HITL · Zero-Hallucination
              Hybrid RAG
            </span>
          </div>

          <h1 className="mx-auto mt-7 max-w-4xl text-4xl font-extrabold tracking-tight text-white sm:text-5xl md:text-6xl md:leading-[1.1]">
            Autonomous Enterprise Operations &amp;
            <span className="mt-1 block bg-gradient-to-r from-cyan-300 via-sky-400 to-indigo-400 bg-clip-text text-transparent">
              Agentic DevOps at Scale
            </span>
          </h1>

          <p className="mx-auto mt-6 max-w-2xl text-sm leading-relaxed text-slate-400 sm:text-base">
            An intelligent enterprise workforce engineered to reason,
            coordinate, and execute safely. Combines pure-Python deterministic
            ICP &amp; policy math, Hybrid BM25 + pgvector citation grounding,
            4-scope memory, and human-in-the-loop governance into one unified
            Operations Control Center.
          </p>

          <div className="mt-9 flex flex-wrap items-center justify-center gap-3.5">
            <Link
              href="/workflows"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-6 py-3 text-sm font-semibold text-white shadow-xl shadow-cyan-500/20 transition hover:brightness-110"
            >
              <span>Explore Operational Dashboard</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <a
              href="#architecture"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700/80 bg-slate-900/70 px-6 py-3 text-sm font-semibold text-slate-200 transition hover:border-slate-500 hover:bg-slate-800/80"
            >
              <span>View System Architecture</span>
              <ArrowDown className="h-4 w-4" />
            </a>
          </div>

          {/* 4 KPI Metric Cards */}
          <div className="mx-auto mt-14 grid max-w-5xl gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {HERO_METRICS.map((item) => (
              <div
                key={item.label}
                className="rounded-2xl border border-slate-800/90 bg-[#0B1221]/90 p-5 text-left transition hover:border-slate-700"
              >
                <p className="font-mono text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                  {item.label}
                </p>
                <p
                  className={`mt-2.5 font-mono text-2xl font-extrabold tracking-tight ${item.color}`}
                >
                  {item.value}
                </p>
                <p className="mt-1.5 text-xs text-slate-400">{item.subtext}</p>
              </div>
            ))}
          </div>
        </section>

        <hr className="border-slate-800/70" />

        {/* ================= 5-STAGE PIPELINE ================= */}
        <section id="pipeline" className="py-20">
          <div className="text-center">
            <span className="inline-flex rounded-full border border-cyan-500/30 bg-cyan-950/40 px-3.5 py-1 font-mono text-[11px] font-semibold uppercase tracking-widest text-cyan-300">
              Orchestration In Depth
            </span>
            <h2 className="mt-4 text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
              The 5-Stage Autonomous Execution Pipeline
            </h2>
            <p className="mx-auto mt-3 max-w-2xl text-sm text-slate-400">
              Every inbound enterprise inquiry cascades through 12 specialized
              LangGraph nodes with real-time SSE tracing, verifiable citations,
              and immutable human approval checkpoints.
            </p>
          </div>

          <div className="mt-12 grid gap-4 md:grid-cols-2 lg:grid-cols-5">
            {PIPELINE_STAGES.map((stage) => (
              <div
                key={stage.badge}
                className="flex flex-col justify-between rounded-2xl border border-slate-800/90 bg-[#0B1221]/90 p-5 transition hover:border-cyan-500/40"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`rounded-md border px-2 py-0.5 font-mono text-[10px] font-bold ${stage.badgeStyle}`}
                    >
                      {stage.badge}
                    </span>
                    <span className="font-mono text-[11px] text-cyan-400">
                      {stage.metric}
                    </span>
                  </div>
                  <h3 className="mt-4 text-base font-bold text-white">
                    {stage.title}
                  </h3>
                  <p className="mt-2.5 text-xs leading-relaxed text-slate-400">
                    {stage.description}
                  </p>
                </div>

                <div className="mt-5 border-t border-slate-800/80 pt-3 font-mono text-[10.5px] text-slate-500">
                  Engine: <span className="text-slate-300">{stage.engine}</span>
                </div>
              </div>
            ))}
          </div>
        </section>

        <hr className="border-slate-800/70" />

        {/* ================= ENTERPRISE ARCHITECTURE BLUEPRINT ================= */}
        <section id="architecture" className="py-20">
          <div className="text-center">
            <span className="inline-flex rounded-full border border-cyan-500/30 bg-cyan-950/40 px-3.5 py-1 font-mono text-[11px] font-semibold uppercase tracking-widest text-cyan-300">
              System Blueprint
            </span>
            <h2 className="mt-4 text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
              End-to-End Enterprise Architecture
            </h2>
            <p className="mx-auto mt-3 max-w-2xl text-sm text-slate-400">
              Strict layered isolation separating Next.js OCC, FastAPI gateway
              governance, LangGraph orchestration, hybrid vector/BM25 RAG, and
              multi-cloud Terraform delivery.
            </p>
          </div>

          {/* Neon-bordered Dark Blueprint Board */}
          <div className="mt-12 rounded-3xl border border-cyan-500/25 bg-[#080E1D] p-5 shadow-2xl shadow-cyan-950/40 sm:p-7">
            <div className="rounded-xl border border-cyan-500/20 bg-gradient-to-r from-cyan-950/60 via-slate-900 to-indigo-950/60 px-5 py-3 text-center">
              <p className="font-mono text-xs font-bold tracking-widest text-cyan-300 sm:text-sm">
                NEXORA — AUTONOMOUS ENTERPRISE OPERATING SYSTEM &amp; AGENTIC
                DEVOPS PLATFORM
              </p>
            </div>

            <div className="mt-6 grid gap-4 lg:grid-cols-4">
              {/* Column 1: Ingestion & OCC */}
              <div className="rounded-2xl border border-blue-500/30 bg-blue-950/20 p-4">
                <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-blue-300">
                  1. OCC &amp; API Gateway
                </p>
                <div className="mt-3 space-y-2.5">
                  <div className="rounded-xl border border-blue-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <Layers className="h-3.5 w-3.5 text-cyan-400" />
                      Next.js 15 OCC (:3001)
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      Live SSE Tracer, HITL Split-Pane, CRM Dossiers, KB Manager
                    </p>
                  </div>
                  <div className="rounded-xl border border-blue-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <Zap className="h-3.5 w-3.5 text-blue-400" />
                      FastAPI Gateway (:8000)
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      HTTP 202 Inbound, 4-Role JWT RBAC, Redis Rate Limit (N6)
                    </p>
                  </div>
                  <div className="rounded-xl border border-blue-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <Lock className="h-3.5 w-3.5 text-amber-400" />
                      Guardrails &amp; PII Mask
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      Prompt injection isolation + secret scrubbing (N7, N8)
                    </p>
                  </div>
                </div>
              </div>

              {/* Column 2: 12-Node LangGraph Engine */}
              <div className="rounded-2xl border border-emerald-500/30 bg-emerald-950/15 p-4">
                <div className="flex items-center justify-between">
                  <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-emerald-300">
                    2. 12-Node LangGraph Core
                  </p>
                  <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[9px] text-emerald-300">
                    ZERO LLM MATH
                  </span>
                </div>
                <div className="mt-3 space-y-2">
                  {[
                    ["intake_classify", "Spam & Intent"],
                    ["research + crm_lookup", "Tavily & Salesforce"],
                    ["knowledge_retrieval", "BM25 + pgvector RRF"],
                    ["lead_qualification", "ICP S ∈ [0,100]"],
                    ["policy_eval → hitl_wait", "ACV > $25k Gate"],
                    ["dispatch + audit_close", "Email, Cal & Memory"],
                  ].map(([node, desc]) => (
                    <div
                      key={node}
                      className="flex items-center justify-between rounded-lg border border-emerald-500/20 bg-[#0B1325] px-3 py-2 text-[11px]"
                    >
                      <span className="font-mono font-semibold text-emerald-300">
                        {node}
                      </span>
                      <span className="text-slate-400">{desc}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Column 3: Hybrid RAG & 4-Scope Memory */}
              <div className="rounded-2xl border border-indigo-500/30 bg-indigo-950/20 p-4">
                <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-indigo-300">
                  3. RAG &amp; 4-Scope Memory
                </p>
                <div className="mt-3 space-y-2.5">
                  <div className="rounded-xl border border-indigo-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <BookOpen className="h-3.5 w-3.5 text-indigo-400" />
                      Citation-Grounded RAG
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      [DocID:Section] verification &amp; KNOWLEDGE_GAP blocker
                    </p>
                  </div>
                  <div className="rounded-xl border border-indigo-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <Cpu className="h-3.5 w-3.5 text-purple-400" />
                      8-Provider LLM Factory
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      OpenAI, Anthropic, Gemini, Azure, Mistral, Groq, Ollama,
                      Fake
                    </p>
                  </div>
                  <div className="rounded-xl border border-indigo-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <Database className="h-3.5 w-3.5 text-sky-400" />
                      4 Isolated Memory Tiers
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      Working (Redis), Semantic, Episodic &amp; Account Dossiers
                    </p>
                  </div>
                </div>
              </div>

              {/* Column 4: HITL & Autonomous DevOps */}
              <div className="rounded-2xl border border-amber-500/30 bg-amber-950/15 p-4">
                <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-amber-300">
                  4. HITL &amp; Agentic DevOps
                </p>
                <div className="mt-3 space-y-2.5">
                  <div className="rounded-xl border border-amber-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <ShieldCheck className="h-3.5 w-3.5 text-amber-400" />
                      Operator Approval Queue
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      Approve / Modify / Reject, 409 anti-replay, 48h expiry
                    </p>
                  </div>
                  <div className="rounded-xl border border-amber-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <GitBranch className="h-3.5 w-3.5 text-emerald-400" />
                      Autonomous Deploy Agent
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      Terraform plan risk audit, log RCA &amp; rollback gating
                    </p>
                  </div>
                  <div className="rounded-xl border border-amber-500/20 bg-[#0B1325] p-3">
                    <div className="flex items-center gap-2 text-xs font-semibold text-white">
                      <Radio className="h-3.5 w-3.5 text-cyan-400" />
                      Live SSE Telemetry Bus
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">
                      X-Trace-Id spans, Last-Event-ID replay &amp; timing bars
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Bottom Row 5: State, Storage & Multi-Cloud */}
            <div className="mt-5 rounded-2xl border border-slate-800 bg-[#0B1221] p-4">
              <p className="text-center font-mono text-[11px] font-bold uppercase tracking-widest text-slate-400">
                5. State, Storage, MCP Integrations &amp; Multi-Cloud
                Infrastructure
              </p>
              <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  [
                    "PostgreSQL 16 + pgvector",
                    "Sessions, HITL Queue, Audit Logs & RLS",
                  ],
                  [
                    "Redis 7 Checkpointer",
                    "LangGraph State, SSE Pub/Sub & Rate Limit",
                  ],
                  [
                    "MCP Tool Broker",
                    "Salesforce, Google Calendar, Tavily, Email",
                  ],
                  [
                    "AWS · Azure · GCP IaC",
                    "Terraform Remote State Lock & GitHub Actions",
                  ],
                ].map(([title, sub]) => (
                  <div
                    key={title}
                    className="rounded-xl border border-slate-800 bg-[#070C17] px-3.5 py-2.5"
                  >
                    <p className="text-xs font-semibold text-white">{title}</p>
                    <p className="mt-0.5 text-[11px] text-slate-400">{sub}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <hr className="border-slate-800/70" />

        {/* ================= PERFORMANCE & CI BENCHMARKS ================= */}
        <section id="benchmarks" className="py-20">
          <div className="grid items-center gap-10 lg:grid-cols-2">
            <div>
              <span className="inline-flex rounded-full border border-emerald-500/30 bg-emerald-950/40 px-3.5 py-1 font-mono text-[11px] font-semibold uppercase tracking-widest text-emerald-300">
                Performance &amp; Governance SLA
              </span>
              <h2 className="mt-4 text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
                Engineered for Zero-Hallucination Governance
              </h2>
              <p className="mt-4 text-sm leading-relaxed text-slate-400">
                In enterprise revenue and infrastructure pipelines, probabilistic
                LLM shortcuts create compliance risk. NEXORA executes all ICP
                qualification math, currency thresholds, and deployment risk
                scoring in pure deterministic Python before any external action
                is taken.
              </p>

              <ul className="mt-6 space-y-3.5 text-xs text-slate-300 sm:text-sm">
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  <span>
                    <strong className="text-white">
                      Zero LLM Math Guarantee:
                    </strong>{" "}
                    ICP scores and <code className="font-mono">Decimal</code>{" "}
                    ACV limits run strictly in{" "}
                    <code className="font-mono">agents/rules.py</code>.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  <span>
                    <strong className="text-white">
                      100% Offline CI Verification:
                    </strong>{" "}
                    478 tests, 6-metric eval harness, and 12-node canonical demo
                    execute offline in under 17 seconds.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  <span>
                    <strong className="text-white">
                      Anti-Replay HITL &amp; 48h Expiry:
                    </strong>{" "}
                    One-time operator decisions (409 Conflict on replay) and
                    automatic expiry logging into append-only audit tables.
                  </span>
                </li>
              </ul>
            </div>

            {/* Right Panel: CI Metrics Breakdown */}
            <div className="rounded-2xl border border-slate-800/90 bg-[#0B1221] p-6 shadow-xl">
              <p className="font-mono text-[11px] font-bold uppercase tracking-widest text-slate-400">
                CI Evaluation Metrics (CLAUDE.md §3.3 — Offline Verified)
              </p>

              <div className="mt-5 space-y-4">
                {BENCHMARK_BARS.map((bar) => (
                  <div key={bar.label}>
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-slate-300">{bar.label}</span>
                      <span
                        className={`font-mono font-bold ${bar.textClass}`}
                      >
                        {bar.value}
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-800">
                      <div
                        className={`h-full rounded-full bg-gradient-to-r ${bar.barClass} ${bar.width}`}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-6 flex items-center justify-between border-t border-slate-800 pt-4 text-xs">
                <span className="font-semibold text-cyan-300">
                  Hallucination / False Claim Rate (CI ≤ 1.0%)
                </span>
                <span className="font-mono text-sm font-extrabold text-emerald-400">
                  0.00% PASS
                </span>
              </div>
            </div>
          </div>
        </section>

        {/* ================= BOTTOM HIGHLIGHT BANNER ================= */}
        <section className="pb-24 pt-6">
          <div className="rounded-3xl border border-slate-800 bg-gradient-to-br from-[#0B1221] via-[#0A1328] to-[#0B1221] p-8 sm:p-10">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-950/40 px-3 py-1 font-mono text-[11px] font-semibold uppercase tracking-widest text-emerald-300">
              <Sparkles className="h-3 w-3" />
              Autonomous Governance Workbench
            </span>
            <h2 className="mt-4 text-2xl font-extrabold text-white sm:text-3xl">
              Explainable Citations &amp; Human-Gated Execution
            </h2>
            <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-400">
              Black-box automation wastes operator hours and risks compliance
              breaches. Whenever a high-value enterprise opportunity (&gt;
              $25,000 ACV) or production Terraform plan arrives, NEXORA
              synthesizes a complete dossier with clickable{" "}
              <code className="font-mono text-cyan-300">[DocID:Section]</code>{" "}
              citations, ICP score breakdowns, and one-click Approve, Modify, or
              Reject controls.
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-3">
              <Link
                href="/approvals"
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-blue-600/25 transition hover:brightness-110"
              >
                <ShieldCheck className="h-4 w-4" />
                <span>Open HITL Approval Queue</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/accounts"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/70 px-5 py-2.5 text-sm font-semibold text-slate-200 transition hover:border-slate-500"
              >
                <Activity className="h-4 w-4 text-emerald-400" />
                <span>Browse Accounts &amp; Dossiers</span>
              </Link>
              <Link
                href="/knowledge"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/70 px-5 py-2.5 text-sm font-semibold text-slate-200 transition hover:border-slate-500"
              >
                <BookOpen className="h-4 w-4 text-indigo-400" />
                <span>Knowledge Base</span>
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-800/80 py-6 text-center text-xs text-slate-500">
        NEXORA — The Autonomous Enterprise Operating System · TechOps Corp
      </footer>
    </div>
  );
}
