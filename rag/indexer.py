"""Knowledge chunk indexer and pipeline orchestrator (Phase 5 Task P5-3).

Extracts named domain entities, computes vector embeddings, persists chunk records
to SQLite/PostgreSQL knowledge_chunks, and populates VectorStoreService for hybrid RAG.
Runs 100% offline when LLM_PROVIDER=fake and VECTOR_STORE=memory.
"""

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.embeddings import Embeddings
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.guardrails import scan_prompt_injection
from backend.app.core.llm import get_embedding_model
from backend.app.core.logging import get_logger
from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from backend.app.repositories.knowledge import (
    KnowledgeChunkRepository,
    KnowledgeDocumentRepository,
)
from rag.chunker import DocumentChunk, SemanticChunker
from rag.entity_extractor import EntityExtractor, default_entity_extractor
from rag.parser import DocumentParser, ParsedDocument
from rag.vector_store import VectorStoreService, get_vector_store

logger = get_logger(__name__)


@dataclass
class IndexingResult:
    """Summary of indexed document, chunks, and extracted entities."""

    document: KnowledgeDocument | None
    chunks: list[KnowledgeChunk] = field(default_factory=list)
    total_chunks: int = 0
    entities_extracted: dict[str, list[str]] = field(default_factory=dict)
    vector_ids: list[str] = field(default_factory=list)


class KnowledgeIndexer:
    """Orchestrates document chunking, entity extraction, embedding, and dual persistence."""

    def __init__(
        self,
        vector_store: VectorStoreService | None = None,
        embedding_model: Embeddings | None = None,
        chunker: SemanticChunker | None = None,
        extractor: EntityExtractor | None = None,
    ) -> None:
        """Initialize indexer with components or default instances."""
        self.embedding_model = embedding_model or get_embedding_model()
        self.vector_store = vector_store or get_vector_store(
            embedding_model=self.embedding_model
        )
        self.chunker = chunker or SemanticChunker()
        self.extractor = extractor or default_entity_extractor

    async def index_document(
        self,
        doc: ParsedDocument,
        session: AsyncSession,
        reindex: bool = False,
    ) -> IndexingResult:
        """Process a ParsedDocument end-to-end: chunk, extract entities, embed, and store."""
        doc_repo = KnowledgeDocumentRepository(session)
        chunk_repo = KnowledgeChunkRepository(session)

        # 1. Check for existing document by content hash
        existing_doc = await doc_repo.get_by_hash(doc.file_hash)
        if existing_doc and not reindex:
            logger.info(
                "Document '%s' already indexed (hash=%s). Reusing existing record.",
                doc.title,
                doc.file_hash,
            )
            existing_chunks = await chunk_repo.list_by_document(existing_doc.id)
            return IndexingResult(
                document=existing_doc,
                chunks=list(existing_chunks),
                total_chunks=len(existing_chunks),
                vector_ids=[str(c.id) for c in existing_chunks],
            )

        # 2. Chunk document into semantic segments with citation tokens
        chunks = self.chunker.chunk_document(doc)
        if not chunks:
            logger.warning("No chunks generated for document '%s'", doc.title)
            # Create empty document record
            new_doc = KnowledgeDocument(
                title=doc.title,
                file_path=str(doc.metadata.get("file_path", doc.doc_id)),
                file_type=doc.file_type,
                file_hash=doc.file_hash,
                total_chunks=0,
                metadata_json=doc.metadata,
            )
            await doc_repo.create(new_doc)
            return IndexingResult(document=new_doc, total_chunks=0)

        # 3. Create or update KnowledgeDocument record
        if existing_doc and reindex:
            doc_record = existing_doc
            doc_record.title = doc.title
            doc_record.total_chunks = len(chunks)
            doc_record.metadata_json = doc.metadata
            await session.commit()
            # Remove any existing chunks in DB for clean re-indexing
            old_chunks = await chunk_repo.list_by_document(existing_doc.id)
            for old in old_chunks:
                await session.delete(old)
            await session.commit()
        else:
            doc_record = KnowledgeDocument(
                title=doc.title,
                file_path=str(doc.metadata.get("file_path", doc.doc_id)),
                file_type=doc.file_type,
                file_hash=doc.file_hash,
                total_chunks=len(chunks),
                metadata_json=doc.metadata,
            )
            await doc_repo.create(doc_record)

        # 4. Extract entities for each chunk and aggregate
        aggregated_entities: dict[str, set[str]] = {
            "products": set(),
            "pricing_tiers": set(),
            "compliance": set(),
            "slas": set(),
            "monetary": set(),
            "infrastructure": set(),
        }

        chunk_texts: list[str] = []
        chunk_metadatas: list[dict[str, Any]] = []
        chunk_ids: list[str] = []

        for chunk in chunks:
            entities = self.extractor.extract(chunk.content)
            for k, val_list in entities.to_dict().items():
                aggregated_entities[k].update(val_list)

            chunk_scan = scan_prompt_injection(chunk.content)
            has_injection_risk = chunk_scan.injection_risk or doc.metadata.get(
                "injection_risk", False
            )

            chunk_meta = {
                **chunk.metadata,
                "document_id": str(doc_record.id),
                "document_title": doc.title,
                "section": chunk.section,
                "citation": chunk.citation,
                "entities": entities.to_dict(),
                "all_entities": entities.all_entities(),
                "token_count": chunk.token_count,
                "page": chunk.page,
                "injection_risk": has_injection_risk,
            }
            if chunk_scan.detected_patterns:
                chunk_meta["injection_patterns"] = chunk_scan.detected_patterns
            chunk.metadata = chunk_meta

            # Deterministic UUID based on document id and chunk index
            cid = str(
                uuid.uuid5(
                    uuid.NAMESPACE_DNS,
                    f"{doc_record.id}_{chunk.chunk_index}_{chunk.section}",
                )
            )
            chunk_ids.append(cid)
            chunk_texts.append(chunk.content)
            chunk_metadatas.append(chunk_meta)

        # 5. Compute vector embeddings in batch
        embeddings = self.embedding_model.embed_documents(chunk_texts)

        # 6. Build and persist KnowledgeChunk records
        db_chunks: list[KnowledgeChunk] = []
        for i, chunk in enumerate(chunks):
            db_chunk = KnowledgeChunk(
                id=uuid.UUID(chunk_ids[i]),
                document_id=doc_record.id,
                document_title=doc.title,
                section_name=chunk.section,
                content=chunk.content,
                chunk_index=chunk.chunk_index,
                embedding=embeddings[i],
                metadata_json=chunk_metadatas[i],
            )
            db_chunks.append(db_chunk)

        await chunk_repo.create_many(db_chunks)

        # 7. Index vectors into VectorStoreService
        self.vector_store.add_texts(
            texts=chunk_texts,
            metadatas=chunk_metadatas,
            ids=chunk_ids,
        )

        final_entities = {k: sorted(v) for k, v in aggregated_entities.items()}

        logger.info(
            "Indexed %d chunks for document '%s' [ID: %s] with citation tokens",
            len(db_chunks),
            doc.title,
            doc_record.id,
        )

        return IndexingResult(
            document=doc_record,
            chunks=db_chunks,
            total_chunks=len(db_chunks),
            entities_extracted=final_entities,
            vector_ids=chunk_ids,
        )

    async def index_chunks(
        self,
        chunks: list[DocumentChunk],
        session: AsyncSession,
        document_id: uuid.UUID | None = None,
        document_title: str = "Standalone Knowledge",
    ) -> list[KnowledgeChunk]:
        """Index standalone DocumentChunk items without a full ParsedDocument."""
        if not chunks:
            return []

        chunk_repo = KnowledgeChunkRepository(session)
        chunk_texts: list[str] = []
        chunk_metadatas: list[dict[str, Any]] = []
        chunk_ids: list[str] = []

        for chunk in chunks:
            entities = self.extractor.extract(chunk.content)
            cid = str(
                uuid.uuid5(
                    uuid.NAMESPACE_DNS,
                    f"{document_id or 'standalone'}_{chunk.chunk_index}_{chunk.section}_{chunk.citation}",
                )
            )
            chunk_ids.append(cid)
            chunk_texts.append(chunk.content)
            chunk_meta = {
                **chunk.metadata,
                "document_id": str(document_id) if document_id else None,
                "document_title": document_title,
                "section": chunk.section,
                "citation": chunk.citation,
                "entities": entities.to_dict(),
                "all_entities": entities.all_entities(),
                "token_count": chunk.token_count,
            }
            chunk_metadatas.append(chunk_meta)

        embeddings = self.embedding_model.embed_documents(chunk_texts)

        db_chunks: list[KnowledgeChunk] = []
        for i, chunk in enumerate(chunks):
            db_chunk = KnowledgeChunk(
                id=uuid.UUID(chunk_ids[i]),
                document_id=document_id,
                document_title=document_title,
                section_name=chunk.section,
                content=chunk.content,
                chunk_index=chunk.chunk_index,
                embedding=embeddings[i],
                metadata_json=chunk_metadatas[i],
            )
            db_chunks.append(db_chunk)

        await chunk_repo.create_many(db_chunks)

        self.vector_store.add_texts(
            texts=chunk_texts,
            metadatas=chunk_metadatas,
            ids=chunk_ids,
        )

        return db_chunks

    async def index_file(
        self,
        file_path: Path | str,
        session: AsyncSession,
        reindex: bool = False,
        doc_id: str | None = None,
        parser: DocumentParser | None = None,
    ) -> IndexingResult:
        """Parse a local file and index its chunks into database and vector store."""
        p = parser or DocumentParser()
        doc = p.parse_file(file_path, doc_id=doc_id)
        return await self.index_document(doc, session=session, reindex=reindex)
