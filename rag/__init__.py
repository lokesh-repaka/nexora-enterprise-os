"""Knowledge & RAG Layer (Phase 5 & 6)."""

from rag.chunker import DocumentChunk, SemanticChunker
from rag.citation import (
    KnowledgeCitation,
    extract_citation_tokens,
    verify_citation_grounding,
)
from rag.entity_extractor import (
    EntityExtractor,
    ExtractedEntities,
    default_entity_extractor,
)
from rag.indexer import IndexingResult, KnowledgeIndexer
from rag.parser import DocumentParser, ParsedDocument
from rag.retriever import (
    BM25Index,
    HybridRetriever,
    RetrievalResult,
    detect_and_block_ungrounded_claims,
    reciprocal_rank_fusion,
    score_rerank,
)
from rag.vector_store import (
    InMemoryVectorStore,
    QdrantVectorStore,
    VectorStoreService,
    get_vector_store,
)

__all__ = [
    "BM25Index",
    "DocumentChunk",
    "DocumentParser",
    "EntityExtractor",
    "ExtractedEntities",
    "HybridRetriever",
    "InMemoryVectorStore",
    "IndexingResult",
    "KnowledgeCitation",
    "KnowledgeIndexer",
    "ParsedDocument",
    "QdrantVectorStore",
    "RetrievalResult",
    "SemanticChunker",
    "VectorStoreService",
    "default_entity_extractor",
    "detect_and_block_ungrounded_claims",
    "extract_citation_tokens",
    "get_vector_store",
    "reciprocal_rank_fusion",
    "score_rerank",
    "verify_citation_grounding",
]
