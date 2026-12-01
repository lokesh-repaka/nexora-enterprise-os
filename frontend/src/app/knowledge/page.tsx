"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  BookOpen,
  FileCode2,
  Hash,
  Lock,
  RefreshCw,
  Search,
  Trash2,
} from "lucide-react";
import { RoleGuard } from "@/components/auth/RoleGuard";
import { UploadDropzone } from "@/components/knowledge/UploadDropzone";
import { apiClient, NexoraApiError } from "@/lib/api";
import type { KnowledgeDocumentItem, KnowledgeUploadResponse } from "@/lib/api";
import { useAuth } from "@/lib/auth/AuthContext";
import { canManageKnowledge } from "@/lib/auth/rbac";

const PAGE_SIZE = 20;

function formatTimestamp(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function KnowledgeManagerContent() {
  const searchParams = useSearchParams();
  const initialCitation = searchParams.get("citation") ?? "";
  const { user } = useAuth();
  const isAdmin = canManageKnowledge(user?.role);

  const [documents, setDocuments] = useState<KnowledgeDocumentItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(initialCitation);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    if (initialCitation) {
      setSearch(initialCitation);
      setPage(1);
    }
  }, [initialCitation]);

  const fetchDocuments = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const res = await apiClient.knowledge.list(
          {
            page,
            size: PAGE_SIZE,
            search: search.trim() || undefined,
          },
          signal
        );
        setDocuments(res.items);
        setTotal(res.total);
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        if (err instanceof NexoraApiError) {
          setError(err.message);
        } else {
          setError("Unable to load knowledge base documents.");
        }
      } finally {
        setLoading(false);
      }
    },
    [page, search]
  );

  useEffect(() => {
    const controller = new AbortController();
    void fetchDocuments(controller.signal);
    return () => controller.abort();
  }, [fetchDocuments]);

  const totalCitations = useMemo(
    () => documents.reduce((acc, doc) => acc + (doc.chunk_count ?? 0), 0),
    [documents]
  );

  const handleUploaded = (_result: KnowledgeUploadResponse) => {
    setPage(1);
    setStatusMessage(
      `Indexed ${_result.doc_id} (${_result.chunks_created} grounded citation chunks).`
    );
    void fetchDocuments();
  };

  const handleDelete = async (doc: KnowledgeDocumentItem) => {
    if (!isAdmin) return;
    setDeletingId(doc.id);
    setError(null);
    setStatusMessage(null);
    try {
      await apiClient.knowledge.delete(doc.id);
      setConfirmDeleteId(null);
      setStatusMessage(`Deleted document ${doc.doc_id} and its RAG chunks.`);
      void fetchDocuments();
    } catch (err) {
      if (err instanceof NexoraApiError) {
        setError(err.message);
      } else {
        setError(`Failed to delete document ${doc.doc_id}.`);
      }
    } finally {
      setDeletingId(null);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-nexora-text">
            Knowledge Base & Grounded Citations
          </h2>
          <p className="mt-1 text-sm text-nexora-muted">
            Manage hybrid BM25 + pgvector knowledge documents powering
            <span className="mx-1 font-mono text-xs text-nexora-accent">
              [DocID:Section]
            </span>
            grounded responses.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="occ-panel px-3.5 py-2 text-right">
            <p className="text-[11px] uppercase tracking-wider text-nexora-muted">
              Documents
            </p>
            <p className="font-mono text-base font-semibold text-nexora-text">
              {total}
            </p>
          </div>
          <div className="occ-panel px-3.5 py-2 text-right">
            <p className="text-[11px] uppercase tracking-wider text-nexora-muted">
              Citation Chunks
            </p>
            <p className="font-mono text-base font-semibold text-nexora-accent">
              {totalCitations}
            </p>
          </div>
        </div>
      </div>

      <UploadDropzone onUploaded={handleUploaded} />

      <div className="occ-panel overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-nexora-border px-5 py-3.5">
          <div className="relative min-w-[260px] flex-1 max-w-md">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-nexora-muted" />
            <input
              type="search"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Filter by Doc ID, citation, or title…"
              className="w-full rounded-lg border border-nexora-border bg-nexora-bg py-1.5 pl-9 pr-3 text-xs text-nexora-text placeholder:text-nexora-muted/70 focus:border-nexora-accent focus:outline-none"
            />
          </div>

          <button
            type="button"
            onClick={() => void fetchDocuments()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-nexora-border bg-nexora-surface px-3 py-1.5 text-xs font-medium text-nexora-text transition hover:border-nexora-accent/50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>

        {statusMessage ? (
          <div className="border-b border-nexora-emerald/30 bg-nexora-emerald/10 px-5 py-2.5 text-xs text-nexora-emerald">
            {statusMessage}
          </div>
        ) : null}

        {error ? (
          <div className="flex items-center gap-2 border-b border-nexora-rose/30 bg-nexora-rose/10 px-5 py-3 text-xs text-nexora-rose">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        ) : null}

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-nexora-border bg-nexora-surface/60 text-[11px] uppercase tracking-wider text-nexora-muted">
                <th className="px-5 py-3 font-medium">Document &amp; ID</th>
                <th className="px-4 py-3 font-medium">Format</th>
                <th className="px-4 py-3 font-medium">Citations / Chunks</th>
                <th className="px-4 py-3 font-medium">SHA-256 Digest</th>
                <th className="px-4 py-3 font-medium">Indexed</th>
                <th className="px-5 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-nexora-border/60">
              {loading && documents.length === 0 ? (
                <tr>
                  <td
                    colSpan={6}
                    className="px-5 py-10 text-center text-nexora-muted"
                  >
                    Loading knowledge base documents…
                  </td>
                </tr>
              ) : documents.length === 0 ? (
                <tr>
                  <td
                    colSpan={6}
                    className="px-5 py-10 text-center text-nexora-muted"
                  >
                    <BookOpen className="mx-auto mb-2 h-6 w-6 opacity-50" />
                    No knowledge documents match the current filter.
                  </td>
                </tr>
              ) : (
                documents.map((doc) => (
                  <tr
                    key={doc.id}
                    className="transition hover:bg-nexora-elevated/30"
                  >
                    <td className="px-5 py-3.5">
                      <div className="flex flex-col gap-0.5">
                        <span className="font-mono text-xs font-semibold text-nexora-accent">
                          {doc.doc_id}
                        </span>
                        <span className="font-medium text-nexora-text">
                          {doc.title}
                        </span>
                        {doc.source_filename ? (
                          <span className="text-[11px] text-nexora-muted">
                            {doc.source_filename}
                          </span>
                        ) : null}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="inline-flex items-center gap-1 rounded-md border border-nexora-border bg-nexora-surface px-2 py-0.5 font-mono text-[11px] uppercase text-nexora-muted">
                        <FileCode2 className="h-3 w-3" />
                        {doc.file_type ?? "text"}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="inline-flex items-center gap-1 rounded-full border border-nexora-accent/30 bg-nexora-accent/10 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-nexora-accent">
                        {doc.chunk_count} chunks
                      </span>
                    </td>
                    <td className="px-4 py-3.5 font-mono text-[11px] text-nexora-muted">
                      {doc.content_sha256 ? (
                        <span
                          title={doc.content_sha256}
                          className="inline-flex items-center gap-1"
                        >
                          <Hash className="h-3 w-3 opacity-60" />
                          {doc.content_sha256.slice(0, 12)}…
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-nexora-muted">
                      {formatTimestamp(doc.created_at)}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <RoleGuard
                        require="admin"
                        fallback={
                          <span
                            title={`Requires admin role (current role: ${user?.role ?? "unauthenticated"})`}
                            className="inline-flex items-center gap-1 rounded-md border border-nexora-border px-2 py-1 text-[11px] text-nexora-muted opacity-60"
                          >
                            <Lock className="h-3 w-3" />
                            Admin only
                          </span>
                        }
                      >
                        {confirmDeleteId === doc.id ? (
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={deletingId === doc.id}
                              onClick={() => void handleDelete(doc)}
                              className="rounded-md bg-nexora-rose px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-rose-400 disabled:opacity-50"
                            >
                              {deletingId === doc.id
                                ? "Deleting…"
                                : "Confirm Delete"}
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteId(null)}
                              className="rounded-md border border-nexora-border px-2 py-1 text-[11px] text-nexora-muted hover:text-nexora-text"
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(doc.id)}
                            className="inline-flex items-center gap-1 rounded-md border border-nexora-rose/30 bg-nexora-rose/10 px-2.5 py-1 text-[11px] font-medium text-nexora-rose transition hover:bg-nexora-rose/20"
                          >
                            <Trash2 className="h-3 w-3" />
                            Delete
                          </button>
                        )}
                      </RoleGuard>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {totalPages > 1 ? (
          <div className="flex items-center justify-between border-t border-nexora-border px-5 py-3 text-xs text-nexora-muted">
            <span>
              Page {page} of {totalPages} ({total} documents)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded-md border border-nexora-border px-2.5 py-1 text-nexora-text disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded-md border border-nexora-border px-2.5 py-1 text-nexora-text disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}

export default function KnowledgePage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-7xl occ-panel p-6 text-sm text-nexora-muted">
          Loading Knowledge Base manager…
        </div>
      }
    >
      <KnowledgeManagerContent />
    </Suspense>
  );
}
