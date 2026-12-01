"use client";

import { usePathname } from "next/navigation";
import { Radio, ShieldAlert } from "lucide-react";

const ROUTE_TITLES: Record<string, { title: string; subtitle: string }> = {
  "/": {
    title: "Operations Overview",
    subtitle: "Real-time enterprise autonomous workflow & governance posture",
  },
  "/workflows": {
    title: "Workflow Execution Trace",
    subtitle: "Inspect live LangGraph sessions, ICP scores, and SSE telemetry",
  },
  "/approvals": {
    title: "Human-in-the-Loop Approval Queue",
    subtitle: "Deterministic governance sign-off for high-stakes enterprise proposals",
  },
  "/accounts": {
    title: "Enterprise Accounts & CRM Dossiers",
    subtitle: "Rolling account memory, contacts, and ICP qualification tiers",
  },
  "/knowledge": {
    title: "Knowledge Base & Hybrid RAG",
    subtitle: "Manage grounded enterprise collateral and citation indices",
  },
};

export function TopHeader() {
  const pathname = usePathname();
  const matchedKey =
    Object.keys(ROUTE_TITLES)
      .filter((k) => k !== "/")
      .find((k) => pathname === k || pathname.startsWith(`${k}/`)) ?? "/";

  const meta = ROUTE_TITLES[matchedKey] ?? ROUTE_TITLES["/"];

  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-nexora-border bg-nexora-surface/80 px-6 backdrop-blur">
      <div className="min-w-0">
        <h1 className="truncate text-base font-semibold text-nexora-text">
          {meta.title}
        </h1>
        <p className="truncate text-xs text-nexora-muted">{meta.subtitle}</p>
      </div>

      <div className="flex items-center gap-3">
        <span className="occ-badge border-nexora-emerald/30 bg-nexora-emerald/10 text-nexora-emerald">
          <Radio className="h-3 w-3" />
          <span>SSE Telemetry Ready</span>
        </span>
        <span className="occ-badge border-nexora-amber/30 bg-nexora-amber/10 text-nexora-amber">
          <ShieldAlert className="h-3 w-3" />
          <span>HITL Gate Enforced</span>
        </span>
      </div>
    </header>
  );
}
