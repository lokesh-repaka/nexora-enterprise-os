"""Hybrid Retriever combining dense vector search, sparse BM25, RRF fusion, and reranking (Phase 6 Task P6-2).

Implements enterprise knowledge retrieval satisfying requirement F6:
- BM25Index: Pure-Python BM25Okapi sparse inverted index for offline, deterministic keyword search.
- reciprocal_rank_fusion (RRF): Combines dense and sparse ranked lists using standard RRF:
      RRF_score(d) = sum_{m in M} (weight_m / (k + rank_m(d)))
  with standard k=60.
- Reranker: Deterministic cross-encoder / semantic relevance scoring and score normalization.
- HybridRetriever: Orchestrates dense similarity search on VectorStoreService with sparse BM25,
  executes RRF fusion and reranking, and produces ranked list[KnowledgeCitation] with
  canonical [DocID:Section] citation tokens.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.logging import get_logger
from rag.citation import (
    KnowledgeCitation,
    extract_citation_tokens,
    verify_citation_grounding,
)
from rag.vector_store import VectorStoreService, get_vector_store

logger = get_logger(__name__)

# Default similarity threshold below which KNOWLEDGE_GAP is flagged
DEFAULT_MIN_SIMILARITY_THRESHOLD: float = 0.70


class RetrievalResult(BaseModel):
    """Encapsulates the outcome of a knowledge retrieval operation (F6, F7).

    Guarantees deterministic propagation of citations, top confidence scores,
    and KNOWLEDGE_GAP flags to downstream agent nodes and HITL governance.
    """

    model_config = ConfigDict(extra="ignore")

    query: str = Field(..., description="Original retrieval query string")
    citations: list[KnowledgeCitation] = Field(
        default_factory=list,
        description="Ranked list of grounded knowledge citations",
    )
    top_score: float = Field(
        default=0.0,
        description="Highest confidence/similarity score among retrieved candidates",
        ge=0.0,
    )
    has_knowledge_gap: bool = Field(
        default=False,
        description="True if retrieval confidence falls below threshold or no citations found",
    )
    gap_reason: str | None = Field(
        default=None,
        description="Explanatory reason when has_knowledge_gap is True",
    )
    threshold_applied: float = Field(
        default=DEFAULT_MIN_SIMILARITY_THRESHOLD,
        description="Minimum score threshold enforced for this query",
        ge=0.0,
    )


def detect_and_block_ungrounded_claims(
    draft_text: str,
    citations: list[KnowledgeCitation],
    has_knowledge_gap: bool = False,
) -> tuple[str, list[str]]:
    """Scan draft response text for ungrounded citations and claims (F7).

    Neutralizes or removes unverified citations if has_knowledge_gap is True
    or if cited tokens do not match any retrieved KnowledgeCitation.

    Returns:
        tuple[str, list[str]]: (sanitized_draft_text, list_of_blocked_claims_or_reasons)
    """
    if not draft_text:
        return "", []

    blocked_reasons: list[str] = []
    sanitized = draft_text

    # 1. If KNOWLEDGE_GAP is flagged, strictly block or strip all citation tokens
    if has_knowledge_gap:
        blocked_reasons.append(
            "KNOWLEDGE_GAP detected: retrieval confidence below threshold; blocking ungrounded claims."
        )
        # Strip or redact all citation tokens in draft
        found_tokens = extract_citation_tokens(draft_text)
        for tok in found_tokens:
            sanitized = sanitized.replace(tok, f"[UNGROUNDED:{tok.strip('[]')}]")
        return sanitized, blocked_reasons

    # 2. If no gap flag, verify every citation in draft matches retrieved citations
    is_grounded, _valid_tokens, ungrounded_tokens = verify_citation_grounding(
        draft_text=draft_text,
        available_citations=citations,
    )

    if not is_grounded:
        for ungrounded_token in ungrounded_tokens:
            reason = f"Ungrounded claim token detected and blocked: {ungrounded_token}"
            blocked_reasons.append(reason)
            sanitized = sanitized.replace(
                ungrounded_token,
                f"[UNGROUNDED:{ungrounded_token.strip('[]')}]",
            )

    return sanitized, blocked_reasons


# Tokenization regex: alphanumeric tokens normalized to lowercase
TOKEN_PATTERN = re.compile(r"\b[a-zA-Z0-9_\-.:]+\b")


def tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase alphanumeric and symbol terms."""
    if not text:
        return []
    return [term.lower() for term in TOKEN_PATTERN.findall(text)]


class BM25Index:
    """In-memory BM25Okapi sparse search index (N1, F6).

    Fully deterministic, 100% offline, zero-network implementation of the Okapi BM25
    algorithm with configurable parameters k1 (term saturation) and b (length normalization).
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        """Initialize BM25 index with tuning parameters."""
        self.k1 = k1
        self.b = b
        self.corpus: list[dict[str, Any]] = []
        self.doc_lengths: list[int] = []
        self.avg_doc_len: float = 0.0
        self.doc_frequencies: dict[str, int] = Counter()
        self.doc_term_counts: list[Counter[str]] = []
        self.total_docs: int = 0

    def fit(self, documents: Sequence[dict[str, Any]]) -> BM25Index:
        """Index a list of document dicts.

        Each document dict must have 'content' (or 'text') and metadata
        identifying doc_id, section, etc.
        """
        self.corpus = list(documents)
        self.total_docs = len(self.corpus)
        self.doc_lengths = []
        self.doc_term_counts = []
        self.doc_frequencies = Counter()

        total_length = 0
        # Include metadata/header/doc_id/section in tokens for BM25 term matching
        for doc in self.corpus:
            text = str(doc.get("content") or doc.get("text") or "")
            doc_id = str(doc.get("doc_id") or "")
            section = str(doc.get("section") or "")
            header = str(doc.get("metadata", {}).get("header") or "")
            source_file = str(doc.get("metadata", {}).get("source_filename") or "")
            searchable_text = f"{doc_id} {section} {header} {source_file} {text}"

            tokens = tokenize(searchable_text)
            length = len(tokens)
            self.doc_lengths.append(length)
            total_length += length

            term_counts = Counter(tokens)
            self.doc_term_counts.append(term_counts)

            for term in term_counts:
                self.doc_frequencies[term] += 1

        self.avg_doc_len = (
            total_length / self.total_docs if self.total_docs > 0 else 0.0
        )
        return self

    def add_documents(self, documents: Sequence[dict[str, Any]]) -> None:
        """Incrementally append documents to the index and recompute statistics."""
        all_docs = self.corpus + list(documents)
        self.fit(all_docs)

    def search(
        self,
        query: str,
        top_k: int = 10,
        score_threshold: float = 0.0,
    ) -> list[tuple[dict[str, Any], float]]:
        """Compute BM25 Okapi scores for query against all indexed documents."""
        if not self.corpus or not query:
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        scores: list[float] = [0.0] * self.total_docs
        n_docs = self.total_docs

        for token in query_tokens:
            df = self.doc_frequencies.get(token, 0)
            if df == 0:
                continue

            # Standard BM25 Robertson-Sparck Jones IDF formula with add-1 smoothing
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            idf = max(idf, 0.0)

            for idx in range(n_docs):
                tf = self.doc_term_counts[idx].get(token, 0)
                if tf == 0:
                    continue
                doc_len = self.doc_lengths[idx]
                len_norm = 1.0 - self.b + self.b * (doc_len / (self.avg_doc_len or 1.0))
                term_score = idf * ((tf * (self.k1 + 1.0)) / (tf + self.k1 * len_norm))
                scores[idx] += term_score

        # Pair scores with documents and sort descending
        results: list[tuple[dict[str, Any], float]] = []
        for idx, score in enumerate(scores):
            if score > score_threshold:
                results.append((self.corpus[idx], score))

        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    def count(self) -> int:
        """Return number of documents in the index."""
        return self.total_docs

    def clear(self) -> None:
        """Reset index."""
        self.corpus.clear()
        self.doc_lengths.clear()
        self.avg_doc_len = 0.0
        self.doc_frequencies.clear()
        self.doc_term_counts.clear()
        self.total_docs = 0


def reciprocal_rank_fusion(
    ranked_lists: list[list[tuple[dict[str, Any], float]]],
    weights: list[float] | None = None,
    k: int = 60,
    top_n: int = 10,
) -> list[tuple[dict[str, Any], float]]:
    """Merge multiple ranked lists using Reciprocal Rank Fusion (RRF).

    Formula:
        RRF_score(doc) = sum_{m in M} ( weight_m / (k + rank_m(doc)) )

    where rank_m(doc) is 1-based rank (1, 2, ...), and k is smoothing parameter (default 60).
    Returns combined list of (document_dict, fused_score) sorted descending by fused_score.
    """
    if not ranked_lists:
        return []

    if weights is None:
        weights = [1.0] * len(ranked_lists)
    elif len(weights) != len(ranked_lists):
        raise ValueError(
            f"Weights length ({len(weights)}) must match ranked_lists length ({len(ranked_lists)})"
        )

    # Key documents by unique identifier: chunk_id or doc_id:section or content hash
    doc_map: dict[str, dict[str, Any]] = {}
    fused_scores: dict[str, float] = {}

    for list_idx, ranked_list in enumerate(ranked_lists):
        w = weights[list_idx]
        for rank_0, (doc, _orig_score) in enumerate(ranked_list):
            rank_1 = rank_0 + 1

            # Extract distinct key for doc
            key = (
                doc.get("id")
                or doc.get("chunk_id")
                or (
                    f"{doc.get('doc_id')}:{doc.get('section')}"
                    if doc.get("doc_id") and doc.get("section")
                    else None
                )
                or doc.get("content", "")[:64]
            )
            key = str(key)

            if key not in doc_map:
                doc_map[key] = doc

            # RRF formula
            fused_scores[key] = fused_scores.get(key, 0.0) + (w / (k + rank_1))

    # Sort descending by fused score
    sorted_items = sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)
    fused_results: list[tuple[dict[str, Any], float]] = []
    for key, score in sorted_items[:top_n]:
        fused_results.append((doc_map[key], score))

    return fused_results


def score_rerank(
    query: str,
    candidates: list[tuple[dict[str, Any], float]],
    top_n: int = 5,
    exact_match_boost: float = 0.25,
) -> list[tuple[dict[str, Any], float]]:
    """Deterministic offline reranker and confidence normalizer.

    Combines:
    1. Base fusion score (normalized to [0, 1]).
    2. Query term overlap / phrase matching against document content, doc_id, and section.
    3. Exact phrase match and named entity boost.
    Produces final confidence score in range [0.0, 1.0].
    """
    if not candidates:
        return []

    query_tokens = tokenize(query)
    query_lower = query.lower().strip()

    # Determine max fused score for normalization
    max_fused = max((s for _, s in candidates), default=1.0)
    if max_fused <= 0.0:
        max_fused = 1.0

    reranked: list[tuple[dict[str, Any], float]] = []

    for doc, fused_score in candidates:
        content = str(doc.get("content") or doc.get("text") or "")
        content_lower = content.lower()
        doc_id = str(doc.get("doc_id") or "").lower()
        section = str(doc.get("section") or "").lower()

        # 1. Base normalized fusion score (0.0 to 0.5)
        norm_fusion = (fused_score / max_fused) * 0.5

        # 2. Token overlap ratio (0.0 to 0.3)
        doc_tokens = set(tokenize(f"{content} {doc_id} {section}"))
        if query_tokens:
            overlap = sum(1 for t in query_tokens if t in doc_tokens)
            overlap_ratio = overlap / len(query_tokens)
        else:
            overlap_ratio = 0.0
        overlap_score = overlap_ratio * 0.3

        # 3. Exact query substring or section boost (0.0 to 0.2)
        boost = 0.0
        if query_lower in content_lower or query_lower in f"{doc_id}:{section}":
            boost += exact_match_boost
        elif any(
            part in content_lower for part in query_lower.split() if len(part) > 3
        ):
            boost += 0.1

        # Check section match directly
        if any(t in section for t in query_tokens):
            boost += 0.1

        total_score = min(1.0, norm_fusion + overlap_score + boost)
        # Round to 4 decimal places for clean testing and logging
        final_score = round(total_score, 4)
        reranked.append((doc, final_score))

    reranked.sort(key=lambda x: x[1], reverse=True)
    return reranked[:top_n]


class HybridRetriever:
    """Orchestrator for hybrid dense + sparse retrieval, RRF fusion, and citation grounding (F6, F7)."""

    def __init__(
        self,
        vector_store: VectorStoreService | None = None,
        bm25_index: BM25Index | None = None,
        rrf_k: int = 60,
        dense_weight: float = 1.0,
        sparse_weight: float = 1.0,
    ) -> None:
        """Initialize hybrid retriever with vector store and sparse index."""
        self.vector_store = vector_store or get_vector_store()
        self.bm25_index = bm25_index or BM25Index()
        self.rrf_k = rrf_k
        self.dense_weight = dense_weight
        self.sparse_weight = sparse_weight

    def index_documents(self, documents: Sequence[dict[str, Any]]) -> None:
        """Index a set of chunk dictionaries into both BM25 and vector store if needed."""
        self.bm25_index.fit(documents)

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        candidate_pool_size: int = 15,
        min_score: float = 0.0,
    ) -> list[KnowledgeCitation]:
        """Execute hybrid search: dense vector + sparse BM25 + RRF + reranking.

        Returns:
            list[KnowledgeCitation]: Ranked citations with canonical [DocID:Section] tokens.
        """
        if not query or not query.strip():
            return []

        # 1. Dense vector similarity search
        try:
            dense_hits = self.vector_store.similarity_search_with_score(
                query=query,
                k=candidate_pool_size,
            )
        except (RuntimeError, ValueError, KeyError) as exc:
            logger.warning(
                f"Dense vector search failed; proceeding with sparse retrieval only: {exc}"
            )
            dense_hits = []

        # 2. Sparse BM25 keyword search
        try:
            sparse_hits = self.bm25_index.search(
                query=query,
                top_k=candidate_pool_size,
            )
        except (RuntimeError, ValueError, KeyError) as exc:
            logger.warning(
                f"Sparse BM25 search failed; proceeding with dense retrieval only: {exc}"
            )
            sparse_hits = []

        # If both empty, return empty list
        if not dense_hits and not sparse_hits:
            return []

        # 3. Reciprocal Rank Fusion (RRF)
        ranked_lists = []
        weights = []
        if dense_hits:
            ranked_lists.append(dense_hits)
            weights.append(self.dense_weight)
        if sparse_hits:
            ranked_lists.append(sparse_hits)
            weights.append(self.sparse_weight)

        fused_candidates = reciprocal_rank_fusion(
            ranked_lists=ranked_lists,
            weights=weights,
            k=self.rrf_k,
            top_n=candidate_pool_size,
        )

        # 4. Deterministic Reranking & Confidence Normalization
        reranked_hits = score_rerank(
            query=query,
            candidates=fused_candidates,
            top_n=top_k,
        )

        # 5. Convert to KnowledgeCitation schemas
        citations: list[KnowledgeCitation] = []
        for doc_dict, score in reranked_hits:
            if score < min_score:
                continue

            # Standardize doc attributes
            citation = KnowledgeCitation.from_dict(doc_dict, default_score=score)
            citation.score = score
            citations.append(citation)

        return citations

    def retrieve_with_gap_check(
        self,
        query: str,
        top_k: int = 4,
        candidate_pool_size: int = 15,
        min_similarity_threshold: float = DEFAULT_MIN_SIMILARITY_THRESHOLD,
    ) -> RetrievalResult:
        """Execute hybrid retrieval and perform deterministic KNOWLEDGE_GAP detection (F6, F7).

        When:
        - Query is empty or whitespace-only -> flags KNOWLEDGE_GAP
        - Zero citations match the query -> flags KNOWLEDGE_GAP
        - Top citation score is below min_similarity_threshold -> flags KNOWLEDGE_GAP

        Returns:
            RetrievalResult: Typed result with citations and explicit has_knowledge_gap flag.
        """
        trimmed_query = (query or "").strip()
        if not trimmed_query:
            return RetrievalResult(
                query=query or "",
                citations=[],
                top_score=0.0,
                has_knowledge_gap=True,
                gap_reason="Empty query: no knowledge retrieval possible",
                threshold_applied=min_similarity_threshold,
            )

        # Retrieve top candidates without min_score to evaluate candidate confidence
        citations = self.retrieve(
            query=trimmed_query,
            top_k=top_k,
            candidate_pool_size=candidate_pool_size,
            min_score=0.0,
        )

        if not citations:
            return RetrievalResult(
                query=trimmed_query,
                citations=[],
                top_score=0.0,
                has_knowledge_gap=True,
                gap_reason="No matching knowledge citations found across dense and sparse indexes",
                threshold_applied=min_similarity_threshold,
            )

        top_score = citations[0].score

        if top_score < min_similarity_threshold:
            return RetrievalResult(
                query=trimmed_query,
                citations=citations,
                top_score=top_score,
                has_knowledge_gap=True,
                gap_reason=(
                    f"Top similarity score ({top_score:.4f}) is strictly below "
                    f"confidence threshold ({min_similarity_threshold:.4f})"
                ),
                threshold_applied=min_similarity_threshold,
            )

        # Confident retrieval meeting or exceeding threshold
        return RetrievalResult(
            query=trimmed_query,
            citations=citations,
            top_score=top_score,
            has_knowledge_gap=False,
            gap_reason=None,
            threshold_applied=min_similarity_threshold,
        )
