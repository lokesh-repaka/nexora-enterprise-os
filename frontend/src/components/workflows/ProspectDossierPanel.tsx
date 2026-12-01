"use client";

import Link from "next/link";
import {
  ArrowRight,
  Gauge,
  ShieldAlert,
  UserCheck,
} from "lucide-react";
import type { WorkflowSessionDetail } from "@/lib/api";
import { IcpTierBadge } from "@/components/ui/StatusBadge";

export function ProspectDossierPanel({
  workflow,
}: {
  workflow: WorkflowSessionDetail;
}) {
  const score = workflow.lead_score ?? 0;
  const scorePct = Math.max(0, Math.min(100, score));
  const snapshot = workflow.state_snapshot ?? {};
  const companyName =
    typeof snapshot.company_name === "string"
      ? snapshot.company_name
      : "Unknown Prospect";
  const headcount =
    typeof snapshot.headcount === "number" ? snapshot.headcount : null;
  const industry =
    typeof snapshot.industry === "string" ? snapshot.industry : null;

  return (
    <section className="occ-panel flex flex-col gap-5 p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-wider text-nexora-accent">
            Prospect & ICP Dossier
          </p>
          <h3 className="mt-1 text-lg font-bold text-nexora-text">
            {companyName}
          </h3>
          <p className="mt-0.5 text-xs text-nexora-muted">
            {industry ?? "Enterprise Prospect"}
            {headcount ? ` · ${headcount.toLocaleString()} seats` : ""}
          </p>
        </div>
        <IcpTierBadge tier={workflow.lead_tier} />
      </div>

      {/* Deterministic ICP Score Bar */}
      <div className="rounded-lg border border-nexora-border bg-nexora-elevated/60 p-4">
        <div className="flex items-center justify-between text-xs">
          <span className="inline-flex items-center gap-1.5 font-medium text-nexora-muted">
            <Gauge className="h-3.5 w-3.5 text-nexora-accent" />
            <span>Deterministic ICP Score</span>
          </span>
          <span className="font-mono text-sm font-bold text-nexora-text">
            {workflow.lead_score !== null ? `${workflow.lead_score} / 100` : "Pending"}
          </span>
        </div>
        <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-nexora-bg">
          <div
            className="h-full rounded-full bg-gradient-to-r from-nexora-accent to-nexora-emerald transition-all"
            style={{ width: `${scorePct}%` }}
          />
        </div>
      </div>

      {/* Key Qualification Metrics */}
      <div className="grid grid-cols-2 gap-3 text-xs">
        <div className="rounded-lg border border-nexora-border bg-nexora-elevated/40 p-3">
          <p className="text-[10px] uppercase tracking-wider text-nexora-muted">
            Estimated ACV
          </p>
          <p className="mt-1 font-mono text-sm font-bold text-nexora-emerald">
            {workflow.estimated_acv ? `$${workflow.estimated_acv}` : "—"}
          </p>
        </div>
        <div className="rounded-lg border border-nexora-border bg-nexora-elevated/40 p-3">
          <p className="text-[10px] uppercase tracking-wider text-nexora-muted">
            Assigned AE
          </p>
          <p className="mt-1 flex items-center gap-1 text-sm font-medium text-nexora-text">
            <UserCheck className="h-3.5 w-3.5 text-nexora-accent" />
            <span>{workflow.assigned_ae_name ?? "Unassigned"}</span>
          </p>
        </div>
        <div className="rounded-lg border border-nexora-border bg-nexora-elevated/40 p-3">
          <p className="text-[10px] uppercase tracking-wider text-nexora-muted">
            Intent / Urgency
          </p>
          <p className="mt-1 font-mono text-xs text-nexora-text">
            {workflow.intent ?? "—"} · {workflow.urgency ?? "—"}
          </p>
        </div>
        <div className="rounded-lg border border-nexora-border bg-nexora-elevated/40 p-3">
          <p className="text-[10px] uppercase tracking-wider text-nexora-muted">
            Sentiment
          </p>
          <p className="mt-1 font-mono text-xs text-nexora-text">
            {workflow.sentiment ?? "—"}
          </p>
        </div>
      </div>

      {/* Deterministic HITL Governance Banner */}
      {workflow.requires_hitl ? (
        <div className="rounded-lg border border-nexora-amber/40 bg-nexora-amber/10 p-4">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-nexora-amber" />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-nexora-amber">
                Human-in-the-Loop Governance Gate Triggered
              </p>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-amber-100/90">
                {(workflow.hitl_reasons.length > 0
                  ? workflow.hitl_reasons
                  : [workflow.hitl_reason ?? "Operator sign-off required"]
                ).map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
              <Link
                href="/approvals"
                className="mt-3 inline-flex items-center gap-1.5 rounded-md bg-nexora-amber px-3 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-amber-400"
              >
                <span>Review in Approval Queue</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
