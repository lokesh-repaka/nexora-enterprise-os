"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  RefreshCw,
} from "lucide-react";
import {
  apiClient,
  NexoraApiError,
  type WorkflowSessionDetail,
} from "@/lib/api";
import { useAuth } from "@/lib/auth/AuthContext";
import { WorkflowStatusBadge } from "@/components/ui/StatusBadge";
import { ProspectDossierPanel } from "@/components/workflows/ProspectDossierPanel";
import { DraftPreviewPanel } from "@/components/workflows/DraftPreviewPanel";
import { EventTimeline } from "@/components/workflows/EventTimeline";

const POLL_INTERVAL_MS = 2000;

const TERMINAL_STATUSES = new Set([
  "COMPLETED",
  "ARCHIVED_SPAM",
  "REJECTED",
  "FAILED",
  "CANCELLED",
]);

const PIPELINE_NODES = [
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

export default function WorkflowDetailPage() {
  const params = useParams<{ id: string }>();
  const workflowId = params?.id;
  const { isAuthenticated } = useAuth();

  const [workflow, setWorkflow] = useState<WorkflowSessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isPolling, setIsPolling] = useState(true);

  const fetchWorkflow = useCallback(async () => {
    if (!isAuthenticated || !workflowId) {
      setLoading(false);
      return;
    }
    try {
      const data = await apiClient.workflows.get(workflowId);
      setWorkflow(data);
      setError(null);
      if (TERMINAL_STATUSES.has(data.status.toUpperCase())) {
        setIsPolling(false);
      }
    } catch (err) {
      setError(
        err instanceof NexoraApiError
          ? err.detail
          : "Failed to load workflow detail."
      );
      setIsPolling(false);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, workflowId]);

  useEffect(() => {
    void fetchWorkflow();
  }, [fetchWorkflow]);

  // Live 2s status polling per CLAUDE.md §4 (stops automatically on terminal status)
  useEffect(() => {
    if (!isAuthenticated || !workflowId || !isPolling) {
      return;
    }
    const timer = setInterval(() => {
      void fetchWorkflow();
    }, POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [isAuthenticated, workflowId, isPolling, fetchWorkflow]);

  const completedSet = new Set(workflow?.node_history ?? []);

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/workflows"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-nexora-muted hover:text-nexora-accent"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Workflows</span>
        </Link>

        <div className="flex items-center gap-2.5">
          {isPolling ? (
            <span className="occ-badge border-nexora-accent/35 bg-nexora-accent/10 text-nexora-accent">
              <Clock className="h-3 w-3 animate-pulse" />
              <span>Polling every 2s</span>
            </span>
          ) : null}
          <button
            type="button"
            onClick={() => void fetchWorkflow()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-nexora-border bg-nexora-elevated px-3 py-1.5 text-xs font-medium text-nexora-text hover:border-nexora-accent/50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error ? (
        <div className="flex items-center gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 p-4 text-sm text-nexora-rose">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {loading && !workflow ? (
        <div className="occ-panel p-10 text-center text-sm text-nexora-muted">
          Loading workflow execution state...
        </div>
      ) : workflow ? (
        <>
          {/* Header & 12-Node Pipeline Progress */}
          <section className="occ-panel p-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="font-mono text-xs text-nexora-muted">
                  Session {workflow.id}
                </p>
                <h2 className="mt-1 font-mono text-lg font-bold text-nexora-text">
                  {workflow.task_id}
                </h2>
              </div>
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs text-nexora-muted">
                  Active Node:{" "}
                  <strong className="text-nexora-accent">
                    {workflow.current_node ?? "—"}
                  </strong>
                </span>
                <WorkflowStatusBadge status={workflow.status} />
              </div>
            </div>

            <ol className="mt-5 grid gap-2 sm:grid-cols-3 lg:grid-cols-6">
              {PIPELINE_NODES.map((node) => {
                const isDone = completedSet.has(node);
                const isCurrent = workflow.current_node === node;
                return (
                  <li
                    key={node}
                    className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-2 font-mono text-[11px] ${
                      isCurrent
                        ? "border-nexora-accent bg-nexora-accent/15 text-nexora-accent"
                        : isDone
                          ? "border-nexora-emerald/35 bg-nexora-emerald/10 text-nexora-emerald"
                          : "border-nexora-border bg-nexora-elevated/40 text-nexora-muted"
                    }`}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{node}</span>
                  </li>
                );
              })}
            </ol>
          </section>

          {/* Split-Pane Dossier + Grounded Draft Preview */}
          <div className="grid gap-6 lg:grid-cols-2">
            <ProspectDossierPanel workflow={workflow} />
            <DraftPreviewPanel workflow={workflow} />
          </div>

          {/* Live SSE Event Tracer & Timing Bars (F19) */}
          <EventTimeline workflowId={workflow.id} />
        </>
      ) : null}
    </div>
  );
}
