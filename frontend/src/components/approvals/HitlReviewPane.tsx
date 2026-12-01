"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  ExternalLink,
  FileEdit,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import {
  apiClient,
  NexoraApiError,
  type ApprovalDecisionResponse,
  type HitlApprovalItem,
} from "@/lib/api";
import { ApproveActionButton } from "@/components/auth/RoleGuard";
import { WorkflowStatusBadge } from "@/components/ui/StatusBadge";

interface HitlReviewPaneProps {
  item: HitlApprovalItem;
  onResolved: (decision: ApprovalDecisionResponse) => void;
}

export function HitlReviewPane({ item, onResolved }: HitlReviewPaneProps) {
  const [revisedSubject, setRevisedSubject] = useState(
    item.proposed_draft_subject
  );
  const [revisedBody, setRevisedBody] = useState(item.proposed_draft_body);
  const [notes, setNotes] = useState(item.operator_notes ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    setRevisedSubject(item.proposed_draft_subject);
    setRevisedBody(item.proposed_draft_body);
    setNotes(item.operator_notes ?? "");
    setError(null);
    setFeedback(null);
  }, [item]);

  const isPending = item.status.toUpperCase() === "PENDING";
  const hasEdits =
    revisedBody.trim() !== item.proposed_draft_body.trim() ||
    revisedSubject.trim() !== item.proposed_draft_subject.trim();

  async function handleApprove() {
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await apiClient.approvals.approve(item.id, {
        notes: notes.trim() || null,
      });
      setFeedback(`Approved by ${res.actor} — workflow resumed.`);
      onResolved(res);
    } catch (err) {
      setError(
        err instanceof NexoraApiError
          ? err.detail
          : "Failed to approve HITL item."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleModify() {
    if (!revisedBody.trim()) {
      setError("Revised draft text cannot be empty.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await apiClient.approvals.modify(item.id, {
        revised_draft_text: revisedBody.trim(),
        revised_draft_subject: revisedSubject.trim() || null,
        notes: notes.trim() || null,
      });
      setFeedback(`Modified draft saved by ${res.actor} — workflow resumed.`);
      onResolved(res);
    } catch (err) {
      setError(
        err instanceof NexoraApiError
          ? err.detail
          : "Failed to save modified draft."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleReject() {
    const reason = notes.trim();
    if (!reason) {
      setError("Enter a rejection rationale in Operator Notes before rejecting.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await apiClient.approvals.reject(item.id, { reason });
      setFeedback(`Rejected by ${res.actor} — outbound dispatch halted.`);
      onResolved(res);
    } catch (err) {
      setError(
        err instanceof NexoraApiError
          ? err.detail
          : "Failed to reject HITL item."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {/* LEFT PANE: Inquiry Context, Deal Value & Policy Trigger Dossier */}
      <section className="occ-panel flex flex-col gap-5 p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-nexora-border pb-4">
          <div>
            <p className="font-mono text-[11px] uppercase tracking-wider text-nexora-amber">
              HITL Governance Dossier
            </p>
            <h3 className="mt-1 font-mono text-base font-bold text-nexora-text">
              {item.task_id}
            </h3>
          </div>
          <WorkflowStatusBadge status={item.status} />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-lg border border-nexora-border bg-nexora-elevated/50 p-3.5">
            <p className="text-[10px] uppercase tracking-wider text-nexora-muted">
              Deal Value Estimate
            </p>
            <p className="mt-1 font-mono text-lg font-bold text-nexora-emerald">
              ${item.deal_value_estimate}
            </p>
          </div>
          <div className="rounded-lg border border-nexora-border bg-nexora-elevated/50 p-3.5">
            <p className="text-[10px] uppercase tracking-wider text-nexora-muted">
              Workflow Trace
            </p>
            {item.workflow_session_id ? (
              <Link
                href={`/workflows/${item.workflow_session_id}`}
                className="mt-1.5 inline-flex items-center gap-1 font-mono text-xs font-semibold text-nexora-accent hover:underline"
              >
                <span>Open Live Trace</span>
                <ExternalLink className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <p className="mt-1 text-xs text-nexora-muted">Not linked</p>
            )}
          </div>
        </div>

        <div className="rounded-lg border border-nexora-amber/40 bg-nexora-amber/10 p-4">
          <p className="flex items-center gap-1.5 text-xs font-semibold text-nexora-amber">
            <ShieldAlert className="h-4 w-4" />
            <span>Deterministic Trigger Reasons</span>
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-amber-100/90">
            {item.trigger_reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>

        <div>
          <label
            htmlFor="operator-notes"
            className="block text-xs font-semibold text-nexora-muted"
          >
            Operator Notes / Rejection Rationale
          </label>
          <textarea
            id="operator-notes"
            rows={4}
            disabled={!isPending || submitting}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Record approval notes or mandatory rejection rationale for the immutable audit log..."
            className="mt-1.5 w-full rounded-lg border border-nexora-border bg-nexora-elevated px-3 py-2 text-sm text-nexora-text outline-none focus:border-nexora-accent disabled:opacity-60"
          />
        </div>

        {item.assigned_operator_id ? (
          <p className="font-mono text-xs text-nexora-muted">
            Reviewed by {item.assigned_operator_id}
            {item.reviewed_at
              ? ` at ${new Date(item.reviewed_at).toLocaleString()}`
              : ""}
          </p>
        ) : null}
      </section>

      {/* RIGHT PANE: Editable Draft Proposal + Grounded Citations + One-Click Decisions */}
      <section className="occ-panel flex flex-col gap-4 p-6">
        <div className="flex items-center justify-between border-b border-nexora-border pb-4">
          <div className="flex items-center gap-2">
            <FileEdit className="h-4 w-4 text-nexora-accent" />
            <h3 className="text-sm font-semibold text-nexora-text">
              Editable Proposal Draft & Source Citations
            </h3>
          </div>
          {hasEdits ? (
            <span className="occ-badge border-nexora-amber/40 bg-nexora-amber/15 text-[10px] text-nexora-amber">
              Edited
            </span>
          ) : null}
        </div>

        <div>
          <label
            htmlFor="draft-subject"
            className="block text-[11px] font-semibold uppercase tracking-wider text-nexora-muted"
          >
            Subject
          </label>
          <input
            id="draft-subject"
            type="text"
            disabled={!isPending || submitting}
            value={revisedSubject}
            onChange={(e) => setRevisedSubject(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-nexora-border bg-nexora-elevated px-3 py-2 text-sm text-nexora-text outline-none focus:border-nexora-accent disabled:opacity-60"
          />
        </div>

        <div>
          <label
            htmlFor="draft-body"
            className="block text-[11px] font-semibold uppercase tracking-wider text-nexora-muted"
          >
            Outbound Email Draft Body
          </label>
          <textarea
            id="draft-body"
            rows={10}
            disabled={!isPending || submitting}
            value={revisedBody}
            onChange={(e) => setRevisedBody(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-nexora-border bg-nexora-bg/80 p-3 font-sans text-sm leading-relaxed text-nexora-text outline-none focus:border-nexora-accent disabled:opacity-60"
          />
        </div>

        <div>
          <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-nexora-muted">
            <BookOpen className="h-3.5 w-3.5 text-nexora-emerald" />
            <span>Grounded Source Citations ({item.cited_sources.length})</span>
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {item.cited_sources.map((src, idx) => {
              const token =
                src.citation_str ??
                (src.doc_id && src.section
                  ? `[${src.doc_id}:${src.section}]`
                  : src.doc_id ?? `source-${idx + 1}`);
              return (
                <Link
                  key={`${token}-${idx}`}
                  href={`/knowledge?citation=${encodeURIComponent(token)}`}
                  className="rounded-md border border-nexora-emerald/35 bg-nexora-emerald/10 px-2.5 py-1 font-mono text-[11px] text-nexora-emerald hover:underline"
                >
                  {token}
                </Link>
              );
            })}
          </div>
        </div>

        {error ? (
          <div className="flex items-start gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 p-3 text-xs text-nexora-rose">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        ) : null}

        {feedback ? (
          <div className="flex items-start gap-2 rounded-lg border border-nexora-emerald/40 bg-nexora-emerald/10 p-3 text-xs text-nexora-emerald">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{feedback}</span>
          </div>
        ) : null}

        <div className="mt-auto flex flex-wrap items-center gap-2.5 border-t border-nexora-border pt-4">
          <ApproveActionButton
            variant="approve"
            disabled={!isPending || submitting}
            onClick={() => void handleApprove()}
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            <span>Approve & Dispatch</span>
          </ApproveActionButton>

          <ApproveActionButton
            variant="modify"
            disabled={!isPending || submitting}
            onClick={() => void handleModify()}
          >
            <FileEdit className="h-3.5 w-3.5" />
            <span>Modify & Resume</span>
          </ApproveActionButton>

          <ApproveActionButton
            variant="reject"
            disabled={!isPending || submitting}
            onClick={() => void handleReject()}
          >
            <XCircle className="h-3.5 w-3.5" />
            <span>Reject & Halt</span>
          </ApproveActionButton>
        </div>
      </section>
    </div>
  );
}
