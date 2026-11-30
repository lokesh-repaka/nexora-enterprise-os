"""KnowledgeCitation Pydantic schema and grounding helpers (Phase 6 Task P6-1).

Canonical schema shared by all retrieval paths (dense vector search, sparse BM25,
hybrid RRF fusion, reranker, and knowledge_retrieval agent node).
Enforces exact [DocID:Section] citation formatting for factual response grounding (F7).
"""

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# Pattern matching citation tokens like [compliance:soc2_summary:scope] or [pricing:rate_card:tier_3]
CITATION_TOKEN_REGEX = re.compile(r"\[([a-zA-Z0-9_\-.:]+)\]")


class KnowledgeCitation(BaseModel):
    """Pydantic schema representing a retrieved internal knowledge citation (F7).

    Guarantees consistent citation attributes across dense, sparse, and hybrid retrieval.
    """

    model_config = ConfigDict(extra="ignore", from_attributes=True)

    doc_id: str = Field(
        ...,
        description="Hierarchical or slugified document identifier (e.g. compliance:soc2_summary)",
        min_length=1,
    )
    section: str = Field(
        ...,
        description="Section header slug within the document (e.g. scope, controls, tier_3)",
        min_length=1,
    )
    content: str = Field(
        ...,
        description="Verbatim or chunked knowledge text supporting the factual claim",
        min_length=1,
    )
    score: float = Field(
        ...,
        description="Relevance or similarity score produced by vector search, BM25, or fusion reranker",
        ge=0.0,
    )
    citation: str | None = Field(
        default=None,
        description="Canonical citation token (e.g. [compliance:soc2_summary:scope]). Auto-generated if None.",
    )
    page: int | None = Field(
        default=None,
        description="Source page number if derived from a multi-page PDF document",
        ge=1,
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary chunk metadata (source filename, document title, tokens, etc.)",
    )
    entities: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Domain named entities extracted from chunk content (products, pricing, SLAs, etc.)",
    )

    @property
    def citation_token(self) -> str:
        """Return the canonical citation token string [DocID:Section]."""
        if self.citation:
            raw = self.citation.strip()
            if not raw.startswith("["):
                raw = f"[{raw}"
            if not raw.endswith("]"):
                raw = f"{raw}]"
            return raw
        return f"[{self.doc_id}:{self.section}]"

    @property
    def token(self) -> str:
        """Short alias for citation_token."""
        return self.citation_token

    def matches_token(self, token_str: str) -> bool:
        """Determine whether a token string in draft text matches this citation."""
        cleaned = token_str.strip().strip("[]").lower()
        canonical_clean = self.citation_token.strip("[]").lower()
        if cleaned == canonical_clean:
            return True
        # Also check doc_id:section directly
        expected = f"{self.doc_id}:{self.section}".lower()
        return cleaned == expected

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        default_score: float = 1.0,
    ) -> "KnowledgeCitation":
        """Construct a KnowledgeCitation from a generic dictionary or search hit."""
        meta = dict(data.get("metadata", {}))

        doc_id = (
            data.get("doc_id")
            or meta.get("doc_id")
            or meta.get("document_id")
            or "unknown_doc"
        )
        section = (
            data.get("section")
            or data.get("section_name")
            or meta.get("section")
            or meta.get("section_name")
            or "general"
        )
        content = (
            data.get("content")
            or data.get("text")
            or meta.get("content")
            or meta.get("text")
            or ""
        )
        raw_score = data.get("score")
        if raw_score is None:
            raw_score = meta.get("score", default_score)
        score = float(raw_score) if raw_score is not None else float(default_score)
        citation_val = data.get("citation") or meta.get("citation")
        page_val = data.get("page") or meta.get("page")
        entities_val = data.get("entities") or meta.get("entities") or {}

        return cls(
            doc_id=str(doc_id),
            section=str(section),
            content=str(content),
            score=score,
            citation=str(citation_val) if citation_val else None,
            page=int(page_val) if page_val is not None else None,
            metadata=meta,
            entities=entities_val,
        )

    @classmethod
    def from_vector_hit(
        cls,
        doc_dict: dict[str, Any],
        score: float,
    ) -> "KnowledgeCitation":
        """Construct KnowledgeCitation from a VectorStoreService similarity search result."""
        meta = dict(doc_dict.get("metadata", {}))
        content = doc_dict.get("text", "")
        doc_id = meta.get("doc_id") or meta.get("document_title") or "unknown_doc"
        section = meta.get("section") or meta.get("section_name") or "general"
        citation_val = meta.get("citation")
        page_val = meta.get("page")
        entities_val = meta.get("entities", {})

        return cls(
            doc_id=str(doc_id),
            section=str(section),
            content=str(content),
            score=round(float(score), 4),
            citation=str(citation_val) if citation_val else None,
            page=int(page_val) if page_val is not None else None,
            metadata=meta,
            entities=entities_val,
        )

    @classmethod
    def from_document_chunk(
        cls,
        chunk: Any,
        score: float = 1.0,
    ) -> "KnowledgeCitation":
        """Construct KnowledgeCitation from a DocumentChunk instance."""
        doc_id = getattr(chunk, "doc_id", "unknown_doc")
        section = getattr(chunk, "section", "general")
        content = getattr(chunk, "content", "")
        citation_val = getattr(chunk, "citation", None)
        page_val = getattr(chunk, "page", None)
        metadata = getattr(chunk, "metadata", {})
        entities = metadata.get("entities", {}) if isinstance(metadata, dict) else {}

        return cls(
            doc_id=str(doc_id),
            section=str(section),
            content=str(content),
            score=float(score),
            citation=str(citation_val) if citation_val else None,
            page=int(page_val) if page_val is not None else None,
            metadata=metadata if isinstance(metadata, dict) else {},
            entities=entities if isinstance(entities, dict) else {},
        )

    @classmethod
    def from_knowledge_chunk(
        cls,
        chunk: Any,
        score: float = 1.0,
    ) -> "KnowledgeCitation":
        """Construct KnowledgeCitation from a SQLAlchemy KnowledgeChunk model instance."""
        meta = getattr(chunk, "metadata_json", {}) or {}
        doc_id = (
            meta.get("doc_id")
            or getattr(chunk, "document_title", None)
            or str(getattr(chunk, "document_id", "unknown_doc"))
        )
        section = (
            getattr(chunk, "section_name", None) or meta.get("section") or "general"
        )
        content = getattr(chunk, "content", "")
        citation_val = meta.get("citation")
        page_val = meta.get("page")
        entities_val = meta.get("entities", {})

        return cls(
            doc_id=str(doc_id),
            section=str(section),
            content=str(content),
            score=float(score),
            citation=str(citation_val) if citation_val else None,
            page=int(page_val) if page_val is not None else None,
            metadata=meta if isinstance(meta, dict) else {},
            entities=entities_val if isinstance(entities_val, dict) else {},
        )


def extract_citation_tokens(text: str) -> list[str]:
    """Extract all citation token strings (e.g. ['[doc_id:section]', ...]) from a text string."""
    if not text:
        return []
    matches = CITATION_TOKEN_REGEX.findall(text)
    # Return formatted with brackets [token]
    return [f"[{m}]" for m in matches]


def verify_citation_grounding(
    draft_text: str,
    available_citations: list[KnowledgeCitation],
) -> tuple[bool, list[str], list[str]]:
    """Verify that all citation tokens in draft_text resolve to available_citations (F7).

    Returns:
        tuple of:
            - is_grounded: True if at least one citation is used and all used tokens are resolved
            - resolved_tokens: list of citation tokens found and successfully matched
            - ungrounded_tokens: list of citation tokens found in text that do not match available citations
    """
    found_tokens = extract_citation_tokens(draft_text)
    if not found_tokens:
        return False, [], []

    resolved: list[str] = []
    ungrounded: list[str] = []

    for token in found_tokens:
        matched = any(cit.matches_token(token) for cit in available_citations)
        if matched:
            if token not in resolved:
                resolved.append(token)
        else:
            if token not in ungrounded:
                ungrounded.append(token)

    is_grounded = len(resolved) > 0 and len(ungrounded) == 0
    return is_grounded, resolved, ungrounded
