"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogIn, LogOut, Radio, ShieldAlert } from "lucide-react";
import { useAuth } from "@/lib/auth/AuthContext";
import { ROLE_BADGE_CLASSES, ROLE_LABELS } from "@/lib/auth/rbac";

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
  const { user, isAuthenticated, logout } = useAuth();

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
        <span className="occ-badge hidden border-nexora-emerald/30 bg-nexora-emerald/10 text-nexora-emerald lg:inline-flex">
          <Radio className="h-3 w-3" />
          <span>SSE Telemetry Ready</span>
        </span>
        <span className="occ-badge hidden border-nexora-amber/30 bg-nexora-amber/10 text-nexora-amber xl:inline-flex">
          <ShieldAlert className="h-3 w-3" />
          <span>HITL Gate Enforced</span>
        </span>

        {isAuthenticated && user ? (
          <div className="flex items-center gap-2.5 border-l border-nexora-border pl-3">
            <span className={`occ-badge ${ROLE_BADGE_CLASSES[user.role]}`}>
              {ROLE_LABELS[user.role]}
            </span>
            <span className="hidden text-xs text-nexora-muted sm:inline">
              {user.email}
            </span>
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-1 rounded-lg border border-nexora-border bg-nexora-elevated px-2.5 py-1.5 text-xs font-medium text-nexora-text transition hover:border-nexora-rose/50 hover:text-nexora-rose"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Sign Out</span>
            </button>
          </div>
        ) : (
          <Link
            href="/login"
            className="inline-flex items-center gap-1.5 rounded-lg bg-nexora-accent px-3 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-sky-300"
          >
            <LogIn className="h-3.5 w-3.5" />
            <span>Sign In</span>
          </Link>
        )}
      </div>
    </header>
  );
}
