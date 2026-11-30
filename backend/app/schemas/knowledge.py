"""Pydantic schemas for Knowledge Base and RAG Ingestion (Phase 5 Task P5-4)."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from rag.citation import KnowledgeCitation


class KnowledgeUploadResponse(BaseModel):
    """Schema returned upon successful knowledge document upload and indexing."""

    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID = Field(
        ...,
        description="Unique UUID primary key of the indexed knowledge document",
    )
    doc_id: str = Field(
        ...,
        description="Hierarchical or slugified document identifier (e.g. compliance:soc2_summary)",
    )
    title: str = Field(
        ...,
        description="Human-readable title of the document",
    )
    chunks_created: int = Field(
        ...,
        description="Total number of semantic chunks produced and vector-indexed",
    )
    sha256: str = Field(
        ...,
        description="Hex-encoded SHA-256 digest of original raw document bytes",
    )
    file_type: str = Field(
        ...,
        description="Normalized file extension (e.g. md, txt, pdf)",
    )
    entities_extracted: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Domain named entities extracted from chunks (products, pricing, SLAs, etc.)",
    )


class KnowledgeDocumentSummary(BaseModel):
    """Summary representation of an indexed knowledge document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    file_path: str
    file_type: str
    file_hash: str
    total_chunks: int
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentListResponse(BaseModel):
    """Paginated list of knowledge documents."""

    items: list[KnowledgeDocumentSummary]
    total: int
    page: int
    page_size: int


class KnowledgeDeleteResponse(BaseModel):
    """Confirmation payload returned on successful knowledge document deletion."""

    document_id: uuid.UUID
    status: str = "deleted"
    chunks_deleted: int


__all__ = [
    "KnowledgeCitation",
    "KnowledgeDeleteResponse",
    "KnowledgeDocumentListResponse",
    "KnowledgeDocumentSummary",
    "KnowledgeUploadResponse",
]
