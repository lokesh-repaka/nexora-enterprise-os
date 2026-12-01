"use client";

import { useRef, useState, type ChangeEvent, type DragEvent, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Lock,
  UploadCloud,
  X,
} from "lucide-react";
import { RoleGuard } from "@/components/auth/RoleGuard";
import { apiClient, NexoraApiError } from "@/lib/api";
import type { KnowledgeUploadResponse } from "@/lib/api";

const ALLOWED_EXTENSIONS = [".md", ".txt", ".pdf"] as const;
const MAX_UPLOAD_BYTES = 10 * 1024 * 1024; // 10 MB (N7)

interface UploadDropzoneProps {
  onUploaded: (result: KnowledgeUploadResponse) => void;
}

function deriveDocId(filename: string): string {
  const stem = filename.replace(/\.[^.]+$/, "");
  return stem
    .toUpperCase()
    .replace(/[^A-Z0-9_-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64);
}

function deriveTitle(filename: string): string {
  const stem = filename.replace(/\.[^.]+$/, "");
  return stem.replace(/[-_]+/g, " ").trim();
}

function validateFile(file: File): string | null {
  const lower = file.name.toLowerCase();
  const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
  if (!hasAllowedExt) {
    return `Unsupported file type. Allowed formats: ${ALLOWED_EXTENSIONS.join(", ")}.`;
  }
  if (file.size === 0) {
    return "File is empty. Please select a non-empty document.";
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return "File exceeds the 10 MB maximum upload limit (N7).";
  }
  return null;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

/**
 * Admin-gated knowledge document ingestion dropzone (F6, N7, F20).
 * Validates .md/.txt/.pdf allowlist and 10 MB cap before calling POST /api/v1/knowledge/upload.
 */
export function UploadDropzone({ onUploaded }: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [docId, setDocId] = useState("");
  const [title, setTitle] = useState("");
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<KnowledgeUploadResponse | null>(null);

  const acceptFile = (file: File) => {
    setError(null);
    setSuccess(null);
    const validationError = validateFile(file);
    if (validationError) {
      setSelectedFile(null);
      setError(validationError);
      return;
    }
    setSelectedFile(file);
    if (!docId.trim()) {
      setDocId(deriveDocId(file.name));
    }
    if (!title.trim()) {
      setTitle(deriveTitle(file.name));
    }
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      acceptFile(file);
    }
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      acceptFile(file);
    }
  };

  const clearSelection = () => {
    setSelectedFile(null);
    setDocId("");
    setTitle("");
    setError(null);
    if (inputRef.current) {
      inputRef.current.value = "";
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedFile) {
      setError("Select or drop a .md, .txt, or .pdf document first.");
      return;
    }
    const cleanDocId = docId.trim();
    const cleanTitle = title.trim();
    if (!cleanDocId || !cleanTitle) {
      setError("Both Document ID and Title are required for grounded citations.");
      return;
    }

    setIsUploading(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await apiClient.knowledge.upload(
        selectedFile,
        cleanDocId,
        cleanTitle
      );
      setSuccess(result);
      clearSelection();
      onUploaded(result);
    } catch (err) {
      if (err instanceof NexoraApiError) {
        setError(err.message);
      } else {
        setError("Failed to upload knowledge document.");
      }
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <RoleGuard
      require="admin"
      fallback={
        <div className="occ-panel flex items-center gap-3 border-nexora-border/70 p-4 text-xs text-nexora-muted">
          <Lock className="h-4 w-4 shrink-0 text-nexora-amber" />
          <div>
            <p className="font-semibold text-nexora-text">
              Read-Only Knowledge Access
            </p>
            <p className="mt-0.5">
              Document ingestion and deletion require the{" "}
              <span className="font-mono text-nexora-amber">admin</span> role
              (F20). You can browse indexed documents and verify citation counts
              below.
            </p>
          </div>
        </div>
      }
    >
      <form onSubmit={handleSubmit} className="occ-panel space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-nexora-text">
              Ingest Grounded Knowledge Document
            </h3>
            <p className="text-xs text-nexora-muted">
              Accepted formats: <span className="font-mono">.md</span>,{" "}
              <span className="font-mono">.txt</span>,{" "}
              <span className="font-mono">.pdf</span> · Max 10 MB · Indexed into
              Hybrid BM25 + pgvector RAG
            </p>
          </div>
          <span className="rounded-md border border-nexora-accent/30 bg-nexora-accent/10 px-2 py-0.5 font-mono text-[11px] font-medium text-nexora-accent">
            ADMIN ONLY
          </span>
        </div>

        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-7 text-center transition ${
            isDragging
              ? "border-nexora-accent bg-nexora-accent/10"
              : "border-nexora-border bg-nexora-surface/40 hover:border-nexora-accent/60"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".md,.txt,.pdf"
            onChange={handleFileChange}
            className="hidden"
            aria-label="Upload knowledge document"
          />
          <UploadCloud className="h-7 w-7 text-nexora-accent" />
          <p className="mt-2 text-sm font-medium text-nexora-text">
            {selectedFile
              ? selectedFile.name
              : "Drag & drop a knowledge document here, or click to browse"}
          </p>
          <p className="mt-1 text-xs text-nexora-muted">
            {selectedFile
              ? `${formatBytes(selectedFile.size)} · Ready for chunking & SHA-256 deduplication`
              : "Markdown (.md), Plain Text (.txt), or PDF (.pdf) up to 10 MB"}
          </p>
        </div>

        {selectedFile ? (
          <div className="flex items-center justify-between rounded-lg border border-nexora-border bg-nexora-elevated/50 px-3 py-2 text-xs">
            <div className="flex items-center gap-2 text-nexora-text">
              <FileText className="h-4 w-4 text-nexora-accent" />
              <span className="font-medium">{selectedFile.name}</span>
              <span className="text-nexora-muted">
                ({formatBytes(selectedFile.size)})
              </span>
            </div>
            <button
              type="button"
              onClick={clearSelection}
              className="rounded p-1 text-nexora-muted hover:bg-nexora-surface hover:text-nexora-text"
              aria-label="Clear selected file"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ) : null}

        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1 text-xs">
            <span className="font-medium text-nexora-muted">
              Citation Document ID (e.g. DOC-PRICING-2026)
            </span>
            <input
              type="text"
              value={docId}
              onChange={(e) => setDocId(e.target.value)}
              placeholder="DOC-SECURITY-SOC2"
              required
              className="w-full rounded-lg border border-nexora-border bg-nexora-bg px-3 py-2 font-mono text-xs text-nexora-text placeholder:text-nexora-muted/60 focus:border-nexora-accent focus:outline-none"
            />
          </label>
          <label className="space-y-1 text-xs">
            <span className="font-medium text-nexora-muted">
              Document Title
            </span>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Enterprise Security & SOC2 Compliance Guide"
              required
              className="w-full rounded-lg border border-nexora-border bg-nexora-bg px-3 py-2 text-xs text-nexora-text placeholder:text-nexora-muted/60 focus:border-nexora-accent focus:outline-none"
            />
          </label>
        </div>

        {error ? (
          <div className="flex items-start gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 px-3 py-2 text-xs text-nexora-rose">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        ) : null}

        {success ? (
          <div className="flex items-start gap-2 rounded-lg border border-nexora-emerald/40 bg-nexora-emerald/10 px-3 py-2 text-xs text-nexora-emerald">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              Indexed <strong className="font-mono">{success.doc_id}</strong> (
              {success.title}) — {success.chunks_created} citation chunks
              created (SHA-256{" "}
              <span className="font-mono">{success.sha256.slice(0, 12)}…</span>
              ).
            </span>
          </div>
        ) : null}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isUploading || !selectedFile}
            className="inline-flex items-center gap-2 rounded-lg bg-nexora-accent px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-sky-300 disabled:cursor-not-allowed disabled:bg-nexora-elevated disabled:text-nexora-muted"
          >
            <UploadCloud className="h-4 w-4" />
            <span>{isUploading ? "Indexing Document…" : "Upload & Index"}</span>
          </button>
        </div>
      </form>
    </RoleGuard>
  );
}
