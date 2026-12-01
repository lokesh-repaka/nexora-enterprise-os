"use client";

import { BookCheck, Mail } from "lucide-react";
import type { WorkflowSessionDetail } from "@/lib/api";

export function DraftPreviewPanel({
  workflow,
}: {
  workflow: WorkflowSessionDetail;
}) {
  return (
    <section className="occ-panel flex flex-col gap-4 p-6">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Mail className="h-4 w-4 text-nexora-accent" />
          <h3 className="text-sm font-semibold text-nexora-text">
            Grounded Proposal Draft Preview
          </h3>
        </div>
        <span className="font-mono text-[11px] text-nexora-muted">
          {workflow.citations.length} citation
          {workflow.citations.length === 1 ? "" : "s"}
        </span>
      </div>

      <div className="rounded-lg border border-nexora-border bg-nexora-elevated/50 px-3.5 py-2.5">
        <p className="text-[10px] uppercase tracking-wider text-nexora-muted">
          Subject
        </p>
        <p className="mt-0.5 text-sm font-medium text-nexora-text">
          {workflow.draft_subject ?? "Draft subject pending response_generator..."}
        </p>
      </div>

      <div className="min-h-[180px] rounded-lg border border-nexora-border bg-nexora-bg/80 p-4">
        {workflow.draft_response ? (
          <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-nexora-text">
            {workflow.draft_response}
          </pre>
        ) : (
          <p className="text-xs italic text-nexora-muted">
            Response draft will appear once the response_generator node completes.
          </p>
        )}
      </div>

      <div>
        <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-nexora-muted">
          <BookCheck className="h-3.5 w-3.5 text-nexora-emerald" />
          <span>Grounded Source Citations</span>
        </p>
        {workflow.citations.length === 0 ? (
          <p className="mt-1.5 text-xs text-nexora-muted">
            No citations attached yet.
          </p>
        ) : (
          <div className="mt-2 flex flex-wrap gap-2">
            {workflow.citations.map((citation) => (
              <span
                key={citation}
                className="rounded-md border border-nexora-emerald/35 bg-nexora-emerald/10 px-2.5 py-1 font-mono text-[11px] text-nexora-emerald"
              >
                {citation}
              </span>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
