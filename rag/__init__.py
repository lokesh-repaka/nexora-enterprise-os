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
from rag.vector_store import (
    InMemoryVectorStore,
    QdrantVectorStore,
    VectorStoreService,
    get_vector_store,
)

__all__ = [
    "DocumentChunk",
    "DocumentParser",
    "EntityExtractor",
    "ExtractedEntities",
    "InMemoryVectorStore",
    "IndexingResult",
    "KnowledgeCitation",
    "KnowledgeIndexer",
    "ParsedDocument",
    "QdrantVectorStore",
    "SemanticChunker",
    "VectorStoreService",
    "default_entity_extractor",
    "extract_citation_tokens",
    "get_vector_store",
    "verify_citation_grounding",
]
