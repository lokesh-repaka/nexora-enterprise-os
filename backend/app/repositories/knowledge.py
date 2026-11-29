"""KnowledgeDocument and KnowledgeChunk repositories for Agentic RAG."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from backend.app.repositories.base import BaseRepository


class KnowledgeDocumentRepository(BaseRepository[KnowledgeDocument]):
    """Repository handling KnowledgeDocument metadata and version tracking."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize KnowledgeDocumentRepository."""
        super().__init__(session, KnowledgeDocument)

    async def get_by_hash(self, file_hash: str) -> KnowledgeDocument | None:
        """Fetch document by SHA-256 content hash."""
        stmt = select(KnowledgeDocument).where(KnowledgeDocument.file_hash == file_hash)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_chunks(
        self,
        document_id: uuid.UUID,
    ) -> KnowledgeDocument | None:
        """Fetch document with all its associated semantic chunks."""
        stmt = (
            select(KnowledgeDocument)
            .options(selectinload(KnowledgeDocument.chunks))
            .where(KnowledgeDocument.id == document_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class KnowledgeChunkRepository(BaseRepository[KnowledgeChunk]):
    """Repository handling KnowledgeChunk persistence and retrieval queries."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize KnowledgeChunkRepository."""
        super().__init__(session, KnowledgeChunk)

    async def create_many(
        self,
        chunks: Sequence[KnowledgeChunk],
    ) -> Sequence[KnowledgeChunk]:
        """Persist multiple knowledge chunks in a single transaction."""
        self.session.add_all(chunks)
        await self.session.commit()
        for chunk in chunks:
            await self.session.refresh(chunk)
        return chunks

    async def list_by_document(
        self,
        document_id: uuid.UUID,
    ) -> Sequence[KnowledgeChunk]:
        """List all chunks belonging to a document in order."""
        stmt = (
            select(KnowledgeChunk)
            .where(KnowledgeChunk.document_id == document_id)
            .order_by(KnowledgeChunk.chunk_index.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_section(
        self,
        section_name: str,
    ) -> Sequence[KnowledgeChunk]:
        """Find chunks corresponding to an exact citation section (e.g. soc2:scope)."""
        stmt = select(KnowledgeChunk).where(KnowledgeChunk.section_name == section_name)
        result = await self.session.execute(stmt)
        return result.scalars().all()
