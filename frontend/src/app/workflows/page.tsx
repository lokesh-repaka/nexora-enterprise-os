"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
} from "lucide-react";
import {
  apiClient,
  NexoraApiError,
  type WorkflowSessionSummary,
} from "@/lib/api";
import { useAuth } from "@/lib/auth/AuthContext";
import { WorkflowStatusBadge } from "@/components/ui/StatusBadge";

const STATUS_FILTERS = [
  { label: "All", value: "" },
  { label: "Running", value: "RUNNING" },
  { label: "HITL Paused", value: "PAUSED_HITL" },
  { label: "Completed", value: "COMPLETED" },
  { label: "Rejected", value: "REJECTED" },
  { label: "Spam", value: "ARCHIVED_SPAM" },
  { label: "Failed", value: "FAILED" },
];

export default function WorkflowsPage() {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const [sessions, setSessions] = useState<WorkflowSessionSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadWorkflows = useCallback(async () => {
    if (!isAuthenticated) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.workflows.list({
        page,
        size: 15,
        status: statusFilter || undefined,
      });
      setSessions(res.items);
      setTotal(res.total);
      setPages(res.pages);
    } catch (err) {
      setError(
        err instanceof NexoraApiError
          ? err.detail
          : "Failed to load workflow sessions."
      );
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, page, statusFilter]);

  useEffect(() => {
    void loadWorkflows();
  }, [loadWorkflows]);

  if (!authLoading && !isAuthenticated) {
    return (
      <div className="occ-panel mx-auto max-w-xl p-8 text-center">
        <Activity className="mx-auto h-8 w-8 text-nexora-accent" />
        <h2 className="mt-3 text-lg font-semibold text-nexora-text">
          Sign in to Inspect Workflow Sessions
        </h2>
        <p className="mt-1 text-sm text-nexora-muted">
          Workflow traces and SSE event streams require an authenticated OCC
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

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="occ-panel flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          {STATUS_FILTERS.map((opt) => (
            <button
              key={opt.value || "ALL"}
              type="button"
              onClick={() => {
                setPage(1);
                setStatusFilter(opt.value);
              }}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                statusFilter === opt.value
                  ? "border-nexora-accent bg-nexora-accent/15 text-nexora-accent"
                  : "border-nexora-border bg-nexora-elevated text-nexora-muted hover:text-nexora-text"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => void loadWorkflows()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-nexora-border bg-nexora-elevated px-3 py-1.5 text-xs font-medium text-nexora-text hover:border-nexora-accent/50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>Refresh</span>
        </button>
      </div>

      {error ? (
        <div className="flex items-center gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 p-3 text-xs text-nexora-rose">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      <div className="occ-panel overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-nexora-border bg-nexora-elevated/60 text-xs uppercase tracking-wider text-nexora-muted">
                <th className="px-4 py-3 font-semibold">Task ID</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold">Current Node</th>
                <th className="px-4 py-3 font-semibold">Updated</th>
                <th className="px-4 py-3 font-semibold text-right">Trace</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-nexora-border">
              {loading && sessions.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-nexora-muted">
                    Loading workflow execution sessions...
                  </td>
                </tr>
              ) : sessions.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-nexora-muted">
                    No workflow sessions found for this status filter.
                  </td>
                </tr>
              ) : (
                sessions.map((wf) => (
                  <tr
                    key={wf.id}
                    className="transition hover:bg-nexora-elevated/40"
                  >
                    <td className="px-4 py-3 font-mono text-xs text-nexora-text">
                      {wf.task_id}
                    </td>
                    <td className="px-4 py-3">
                      <WorkflowStatusBadge status={wf.status} />
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-nexora-accent">
                      {wf.current_node ?? "—"}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-nexora-muted">
                      {new Date(wf.updated_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        href={`/workflows/${wf.id}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-nexora-accent hover:underline"
                      >
                        <span>Inspect Trace</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-nexora-border px-4 py-3 text-xs text-nexora-muted">
          <span>
            Showing {sessions.length} of {total} sessions (Page {page} of {pages})
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded border border-nexora-border px-2.5 py-1 text-nexora-text disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              <span>Prev</span>
            </button>
            <button
              type="button"
              disabled={page >= pages}
              onClick={() => setPage((p) => Math.min(pages, p + 1))}
              className="inline-flex items-center gap-1 rounded border border-nexora-border px-2.5 py-1 text-nexora-text disabled:opacity-40"
            >
              <span>Next</span>
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
