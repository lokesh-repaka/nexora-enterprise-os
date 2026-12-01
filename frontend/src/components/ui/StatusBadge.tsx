"use client";

const WORKFLOW_STATUS_STYLES: Record<string, string> = {
  COMPLETED: "border-nexora-emerald/35 bg-nexora-emerald/15 text-nexora-emerald",
  PAUSED_HITL: "border-nexora-amber/40 bg-nexora-amber/15 text-nexora-amber",
  RUNNING: "border-nexora-accent/35 bg-nexora-accent/15 text-nexora-accent",
  ACCEPTED: "border-nexora-accent/35 bg-nexora-accent/15 text-nexora-accent",
  PENDING: "border-nexora-indigo/35 bg-nexora-indigo/15 text-nexora-indigo",
  FAILED: "border-nexora-rose/40 bg-nexora-rose/15 text-nexora-rose",
  REJECTED: "border-nexora-rose/40 bg-nexora-rose/15 text-nexora-rose",
  ARCHIVED_SPAM: "border-slate-500/35 bg-slate-500/15 text-slate-300",
  CANCELLED: "border-slate-500/35 bg-slate-500/15 text-slate-300",
};

const ICP_TIER_STYLES: Record<string, string> = {
  TIER_1_ENTERPRISE:
    "border-nexora-indigo/40 bg-nexora-indigo/15 text-indigo-300",
  TIER_2_MIDMARKET:
    "border-nexora-accent/35 bg-nexora-accent/15 text-nexora-accent",
  TIER_2_GROWTH:
    "border-nexora-accent/35 bg-nexora-accent/15 text-nexora-accent",
  TIER_3_SELFSERVE: "border-slate-500/35 bg-slate-500/15 text-slate-300",
  TIER_3_STANDARD: "border-slate-500/35 bg-slate-500/15 text-slate-300",
  UNQUALIFIED: "border-nexora-rose/35 bg-nexora-rose/15 text-nexora-rose",
};

export function WorkflowStatusBadge({ status }: { status: string }) {
  const normalized = status.toUpperCase();
  const style =
    WORKFLOW_STATUS_STYLES[normalized] ??
    "border-slate-500/35 bg-slate-500/15 text-slate-300";

  return (
    <span className={`occ-badge font-mono text-[11px] ${style}`}>
      {normalized}
    </span>
  );
}

export function IcpTierBadge({ tier }: { tier: string | null | undefined }) {
  if (!tier) {
    return (
      <span className="occ-badge border-slate-600/30 bg-slate-700/20 text-nexora-muted">
        Unclassified
      </span>
    );
  }
  const normalized = tier.toUpperCase();
  const style =
    ICP_TIER_STYLES[normalized] ??
    "border-slate-500/35 bg-slate-500/15 text-slate-300";

  return (
    <span className={`occ-badge font-mono text-[11px] ${style}`}>
      {normalized.replaceAll("_", " ")}
    </span>
  );
}
