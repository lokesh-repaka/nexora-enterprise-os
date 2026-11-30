"""Semantic and section-aware document chunker (Phase 5 Task P5-2).

Splits parsed documents into semantically coherent chunks tagged with
section names and structured citation tokens [DocID:Section] (F6).
"""

import re
from dataclasses import dataclass, field
from typing import Any

from backend.app.core.guardrails import scrub_secrets
from rag.parser import ParsedDocument


def _slugify(text: str) -> str:
    """Normalize a section header string into a clean lowercase slug."""
    # Convert characters to lowercase
    slug = text.lower().strip()
    # Replace hyphens and spaces with underscores
    slug = re.sub(r"[\s\-]+", "_", slug)
    # Remove any character that is not alphanumeric or underscore
    slug = re.sub(r"[^\w_]", "", slug)
    # Strip leading/trailing underscores
    slug = slug.strip("_")
    return slug or "section"


def _split_text_with_overlap(
    text: str, chunk_size: int, chunk_overlap: int
) -> list[str]:
    """Split text recursively on natural boundaries with configurable overlap."""
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        if end < text_len:
            # Try to find a natural boundary before end
            boundary = -1
            # 1. Paragraph boundary
            p_idx = text.rfind("\n\n", start, end)
            if p_idx != -1 and p_idx > start + (chunk_size // 3):
                boundary = p_idx + 2
            # 2. Sentence boundary (. / ? / !)
            if boundary == -1:
                for sep in [". ", "? ", "! ", "\n"]:
                    s_idx = text.rfind(sep, start, end)
                    if s_idx != -1 and s_idx > start + (chunk_size // 3):
                        boundary = s_idx + len(sep)
                        break
            # 3. Word boundary (space)
            if boundary == -1:
                w_idx = text.rfind(" ", start, end)
                if w_idx != -1 and w_idx > start + (chunk_size // 3):
                    boundary = w_idx + 1

            if boundary != -1:
                end = boundary

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= text_len:
            break
        # Advance by chunk_size minus overlap
        step = max(1, (end - start) - chunk_overlap)
        start += step

    return chunks


@dataclass
class DocumentChunk:
    """A semantic chunk derived from a parsed document carrying citations."""

    content: str
    doc_id: str
    section: str
    page: int | None = None
    chunk_index: int = 0
    citation: str = ""
    token_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class SemanticChunker:
    """Configurable semantic and section-aware document chunker."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 100) -> None:
        """Initialize chunker with size and overlap limits."""
        if chunk_size <= 0:
            raise ValueError(f"chunk_size must be positive, got {chunk_size}")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError(
                f"chunk_overlap ({chunk_overlap}) must be non-negative and less than chunk_size ({chunk_size})"
            )
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_document(self, doc: ParsedDocument) -> list[DocumentChunk]:
        """Split a ParsedDocument into citation-grounded DocumentChunk objects."""
        chunks: list[DocumentChunk] = []
        global_index = 0

        # Case 1: Markdown or structured document with explicit sections
        if doc.file_type == "md" and doc.sections:
            for sec in doc.sections:
                header = sec["header"]
                section_slug = _slugify(header)
                section_text = sec["text"]

                sub_chunks = _split_text_with_overlap(
                    section_text, self.chunk_size, self.chunk_overlap
                )
                for sub_text in sub_chunks:
                    # Pre-chunking secret scrub defense (N7, N8)
                    scrub_res = scrub_secrets(sub_text)
                    clean_text = scrub_res.sanitized_text

                    citation = f"[{doc.doc_id}:{section_slug}]"
                    token_est = max(1, len(clean_text) // 4)
                    chunk_meta = {
                        **doc.metadata,
                        "doc_id": doc.doc_id,
                        "section": section_slug,
                        "header": header,
                        "citation": citation,
                    }
                    if scrub_res.has_secrets:
                        chunk_meta["secrets_scrubbed"] = True
                    chunks.append(
                        DocumentChunk(
                            content=clean_text,
                            doc_id=doc.doc_id,
                            section=section_slug,
                            page=1,
                            chunk_index=global_index,
                            citation=citation,
                            token_count=token_est,
                            metadata=chunk_meta,
                        )
                    )
                    global_index += 1

        # Case 2: Multi-page document (e.g. PDF)
        elif doc.file_type == "pdf" and doc.pages:
            for page_info in doc.pages:
                page_num = page_info["page_number"]
                page_text = page_info["text"]
                if not page_text.strip():
                    continue

                sub_chunks = _split_text_with_overlap(
                    page_text, self.chunk_size, self.chunk_overlap
                )
                for sub_text in sub_chunks:
                    scrub_res = scrub_secrets(sub_text)
                    clean_text = scrub_res.sanitized_text

                    section_slug = f"page_{page_num}"
                    citation = f"[{doc.doc_id}:p{page_num}]"
                    token_est = max(1, len(clean_text) // 4)
                    chunk_meta = {
                        **doc.metadata,
                        "doc_id": doc.doc_id,
                        "section": section_slug,
                        "page": page_num,
                        "citation": citation,
                    }
                    if scrub_res.has_secrets:
                        chunk_meta["secrets_scrubbed"] = True
                    chunks.append(
                        DocumentChunk(
                            content=clean_text,
                            doc_id=doc.doc_id,
                            section=section_slug,
                            page=page_num,
                            chunk_index=global_index,
                            citation=citation,
                            token_count=token_est,
                            metadata=chunk_meta,
                        )
                    )
                    global_index += 1

        # Case 3: Plain text or generic fallback
        else:
            sub_chunks = _split_text_with_overlap(
                doc.text, self.chunk_size, self.chunk_overlap
            )
            for i, sub_text in enumerate(sub_chunks):
                scrub_res = scrub_secrets(sub_text)
                clean_text = scrub_res.sanitized_text

                section_slug = f"section_{i + 1}"
                citation = f"[{doc.doc_id}:{section_slug}]"
                token_est = max(1, len(clean_text) // 4)
                chunk_meta = {
                    **doc.metadata,
                    "doc_id": doc.doc_id,
                    "section": section_slug,
                    "citation": citation,
                }
                if scrub_res.has_secrets:
                    chunk_meta["secrets_scrubbed"] = True
                chunks.append(
                    DocumentChunk(
                        content=clean_text,
                        doc_id=doc.doc_id,
                        section=section_slug,
                        page=1,
                        chunk_index=global_index,
                        citation=citation,
                        token_count=token_est,
                        metadata=chunk_meta,
                    )
                )
                global_index += 1

        return chunks
