"""Knowledge document and chunk models for Agentic RAG."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from backend.app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class KnowledgeDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Indexed internal knowledge document (collateral, rate cards, security summaries)."""

    __tablename__ = "knowledge_documents"

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    file_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    file_hash: Mapped[str] = mapped_column(
        String(64),
        index=True,
        nullable=False,
    )
    total_chunks: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSON_TYPE,
        default=dict,
        nullable=False,
    )

    # Relationship
    chunks: Mapped[list["KnowledgeChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="KnowledgeChunk.chunk_index",
    )


class KnowledgeChunk(Base, UUIDPrimaryKeyMixin):
    """Semantic chunk with embedding vector and citations for hybrid retrieval."""

    __tablename__ = "knowledge_chunks"

    document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    document_title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    section_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    embedding: Mapped[list[float] | None] = mapped_column(
        JSON_TYPE,
        nullable=True,
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSON_TYPE,
        default=dict,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    # Relationship
    document: Mapped[KnowledgeDocument | None] = relationship(
        back_populates="chunks",
    )
