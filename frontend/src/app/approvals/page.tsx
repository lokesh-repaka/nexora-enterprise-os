"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Lock,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { apiClient, NexoraApiError, type HitlApprovalItem } from "@/lib/api";
import { useAuth } from "@/lib/auth/AuthContext";
import { HitlReviewPane } from "@/components/approvals/HitlReviewPane";
import { WorkflowStatusBadge } from "@/components/ui/StatusBadge";

const QUEUE_FILTERS = [
  { label: "Pending", value: "PENDING" },
  { label: "Approved", value: "APPROVED" },
  { label: "Modified", value: "MODIFIED" },
  { label: "Rejected", value: "REJECTED" },
  { label: "All", value: "ALL" },
];

export default function ApprovalsPage() {
  const { user, isAuthenticated, isLoading: authLoading, canApprove } = useAuth();
  const [items, setItems] = useState<HitlApprovalItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("PENDING");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    if (!isAuthenticated || !canApprove) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.approvals.list({
        status: statusFilter,
        page: 1,
        size: 50,
      });
      setItems(res.items);
      if (res.items.length > 0) {
        setSelectedId((prev) =>
          prev && res.items.some((i) => i.id === prev) ? prev : res.items[0].id
        );
      } else {
        setSelectedId(null);
      }
    } catch (err) {
      setError(
        err instanceof NexoraApiError
          ? err.detail
          : "Failed to load HITL approval queue."
      );
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, canApprove, statusFilter]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  if (!authLoading && !isAuthenticated) {
    return (
      <div className="occ-panel mx-auto max-w-xl p-8 text-center">
        <ShieldCheck className="mx-auto h-8 w-8 text-nexora-amber" />
        <h2 className="mt-3 text-lg font-semibold text-nexora-text">
          Sign in to Review HITL Approvals
        </h2>
        <p className="mt-1 text-sm text-nexora-muted">
          Governance approvals require an authenticated operator or admin
          session.
        </p>
        <Link
          href="/login"
          className="mt-4 inline-flex items-center gap-2 rounded-lg bg-nexora-accent px-4 py-2 text-sm font-semibold text-slate-950"
        >
          <span>Sign In</span>
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    );
  }

  if (!authLoading && isAuthenticated && !canApprove) {
    return (
      <div className="occ-panel mx-auto max-w-xl p-8 text-center">
        <Lock className="mx-auto h-8 w-8 text-nexora-amber" />
        <h2 className="mt-3 text-lg font-semibold text-nexora-text">
          Operator or Admin Role Required (F20)
        </h2>
        <p className="mt-1 text-sm text-nexora-muted">
          Your current role (
          <code className="font-mono text-nexora-accent">{user?.role}</code>)
          cannot approve, reject, or modify HITL proposals. Sign in as{" "}
          <code className="font-mono text-nexora-amber">operator</code> or{" "}
          <code className="font-mono text-nexora-emerald">admin</code>.
        </p>
      </div>
    );
  }

  const selectedItem = items.find((i) => i.id === selectedId) ?? null;

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="occ-panel flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          {QUEUE_FILTERS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => setStatusFilter(opt.value)}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                statusFilter === opt.value
                  ? "border-nexora-amber bg-nexora-amber/15 text-nexora-amber"
                  : "border-nexora-border bg-nexora-elevated text-nexora-muted hover:text-nexora-text"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => void loadQueue()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-nexora-border bg-nexora-elevated px-3 py-1.5 text-xs font-medium text-nexora-text hover:border-nexora-accent/50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>Refresh Queue</span>
        </button>
      </div>

      {error ? (
        <div className="flex items-center gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 p-3 text-xs text-nexora-rose">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {/* Queue Selector Strip */}
      {items.length > 0 ? (
        <div className="flex gap-2.5 overflow-x-auto pb-1">
          {items.map((item) => {
            const active = item.id === selectedId;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setSelectedId(item.id)}
                className={`min-w-[230px] shrink-0 rounded-xl border p-3.5 text-left transition ${
                  active
                    ? "border-nexora-amber bg-nexora-amber/10"
                    : "border-nexora-border bg-nexora-surface hover:border-nexora-accent/40"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-xs font-semibold text-nexora-text">
                    {item.task_id}
                  </span>
                  <WorkflowStatusBadge status={item.status} />
                </div>
                <p className="mt-1.5 font-mono text-sm font-bold text-nexora-emerald">
                  ${item.deal_value_estimate}
                </p>
                <p className="mt-0.5 truncate text-xs text-nexora-muted">
                  {item.proposed_draft_subject}
                </p>
              </button>
            );
          })}
        </div>
      ) : null}

      {loading && items.length === 0 ? (
        <div className="occ-panel p-10 text-center text-sm text-nexora-muted">
          Loading HITL governance approval queue...
        </div>
      ) : selectedItem ? (
        <HitlReviewPane
          item={selectedItem}
          onResolved={() => {
            void loadQueue();
          }}
        />
      ) : (
        <div className="occ-panel p-10 text-center text-sm text-nexora-muted">
          No approval items in status{" "}
          <code className="font-mono text-nexora-accent">{statusFilter}</code>.
        </div>
      )}
    </div>
  );
}
