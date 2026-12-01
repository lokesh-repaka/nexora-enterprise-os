import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BookOpen,
  Building2,
  ShieldCheck,
} from "lucide-react";

const GRAPH_NODES = [
  "intake_classify",
  "research_enrichment",
  "crm_lookup",
  "knowledge_retrieval",
  "lead_qualification",
  "response_generator",
  "document_generate",
  "policy_eval",
  "hitl_wait",
  "dispatch_sync",
  "followup_schedule",
  "audit_close",
];

const QUICK_CARDS = [
  {
    title: "Workflow Sessions",
    description:
      "Monitor live 12-node LangGraph runs, ICP qualification breakdowns, and real-time SSE traces.",
    href: "/workflows",
    icon: Activity,
    accent: "text-nexora-accent",
  },
  {
    title: "HITL Approval Queue",
    description:
      "Review high-stakes proposals (> $25k ACV, custom discounts, or low confidence) before dispatch.",
    href: "/approvals",
    icon: ShieldCheck,
    accent: "text-nexora-amber",
  },
  {
    title: "Accounts & CRM",
    description:
      "Browse enterprise accounts, primary contacts, and persistent rolling account dossiers.",
    href: "/accounts",
    icon: Building2,
    accent: "text-nexora-emerald",
  },
  {
    title: "Knowledge Base",
    description:
      "Upload enterprise compliance and pricing collateral powering citation-grounded hybrid RAG.",
    href: "/knowledge",
    icon: BookOpen,
    accent: "text-nexora-indigo",
  },
];

export default function DashboardPage() {
  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <section className="occ-panel p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="font-mono text-xs uppercase tracking-widest text-nexora-accent">
              TechOps Corp · Autonomous Enterprise OS
            </p>
            <h2 className="mt-1 text-2xl font-bold text-nexora-text">
              NEXORA Operations Control Center
            </h2>
            <p className="mt-1 max-w-2xl text-sm text-nexora-muted">
              Unified command surface for deterministic lead qualification,
              citation-grounded proposal synthesis, and human-in-the-loop
              governance.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link
              href="/approvals"
              className="inline-flex items-center gap-2 rounded-lg bg-nexora-accent px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-sky-300"
            >
              <span>Open Approval Queue</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {QUICK_CARDS.map((card) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.href}
              href={card.href}
              className="occ-panel group flex flex-col justify-between p-5 transition hover:border-nexora-accent/50"
            >
              <div>
                <div className="flex items-center justify-between">
                  <Icon className={`h-5 w-5 ${card.accent}`} />
                  <ArrowRight className="h-4 w-4 text-nexora-muted transition group-hover:translate-x-0.5 group-hover:text-nexora-accent" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-nexora-text">
                  {card.title}
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-nexora-muted">
                  {card.description}
                </p>
              </div>
            </Link>
          );
        })}
      </section>

      <section className="occ-panel p-6">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-nexora-text">
              Authoritative 12-Node LangGraph Execution Pipeline
            </h3>
            <p className="mt-0.5 text-xs text-nexora-muted">
              Zero LLM math · Deterministic HITL interrupt before{" "}
              <code className="font-mono text-nexora-amber">hitl_wait</code>
            </p>
          </div>
          <span className="font-mono text-xs text-nexora-muted">
            12 Nodes Registered
          </span>
        </div>

        <ol className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {GRAPH_NODES.map((node, index) => (
            <li
              key={node}
              className={`flex items-center gap-2.5 rounded-lg border px-3 py-2 font-mono text-xs ${
                node === "hitl_wait"
                  ? "border-nexora-amber/40 bg-nexora-amber/10 text-nexora-amber"
                  : "border-nexora-border bg-nexora-elevated/60 text-nexora-text"
              }`}
            >
              <span className="text-[10px] text-nexora-muted">
                {String(index + 1).padStart(2, "0")}
              </span>
              <span className="truncate">{node}</span>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
