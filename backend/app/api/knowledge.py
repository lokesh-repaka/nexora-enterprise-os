"""Knowledge Base and RAG Ingestion API endpoints (Phase 5 Task P5-4).

Implements POST /api/v1/knowledge/upload with strict RBAC (admin only),
file size enforcement (capped at 10 MB, N7), extension allowlist (.md, .txt, .pdf),
and automated hybrid chunking and embedding indexing (F6).
"""

import uuid
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_async_session
from backend.app.core.logging import get_logger
from backend.app.core.security import TokenPayload, require_admin
from backend.app.models.knowledge import KnowledgeDocument
from backend.app.repositories.knowledge import (
    KnowledgeChunkRepository,
    KnowledgeDocumentRepository,
)
from backend.app.schemas.knowledge import (
    KnowledgeDeleteResponse,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentSummary,
    KnowledgeUploadResponse,
)
from rag.indexer import KnowledgeIndexer
from rag.parser import DocumentParser
from rag.vector_store import get_vector_store

logger = get_logger(__name__)

router = APIRouter(prefix="/knowledge", tags=["Knowledge & RAG"])

# Strict security boundaries (N7)
MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB cap
ALLOWED_EXTENSIONS: set[str] = {".md", ".txt", ".pdf"}


@router.get(
    "",
    response_model=KnowledgeDocumentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List and search indexed knowledge documents",
    description="Retrieve paginated list of internal knowledge documents with optional substring query filter (Admin only, F20).",
)
async def list_knowledge_documents(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_admin)],
    page: Annotated[int, Query(ge=1, description="Page number (1-based)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    q: Annotated[
        str | None,
        Query(
            description="Optional substring search filter matching document title or file_path"
        ),
    ] = None,
) -> KnowledgeDocumentListResponse:
    """List knowledge documents with pagination and optional search filter (Admin only)."""
    offset = (page - 1) * page_size

    # Build filtered query
    base_stmt = select(KnowledgeDocument)
    count_stmt = select(func.count(KnowledgeDocument.id))

    if q and q.strip():
        term = f"%{q.strip()}%"
        filter_clause = or_(
            KnowledgeDocument.title.ilike(term),
            KnowledgeDocument.file_path.ilike(term),
            KnowledgeDocument.file_type.ilike(term),
        )
        base_stmt = base_stmt.where(filter_clause)
        count_stmt = count_stmt.where(filter_clause)

    # Execute count
    total_result = await session.execute(count_stmt)
    total = total_result.scalar_one()

    # Execute items query
    stmt = (
        base_stmt.order_by(KnowledgeDocument.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    result = await session.execute(stmt)
    docs = result.scalars().all()

    items = [KnowledgeDocumentSummary.model_validate(doc) for doc in docs]

    return KnowledgeDocumentListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/{document_id}",
    response_model=KnowledgeDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete knowledge document and purge indexed chunks",
    description="Deletes a knowledge document by UUID, cascades to relational chunks, and deletes vector store items (Admin only, F20).",
)
async def delete_knowledge_document(
    document_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_admin)],
) -> KnowledgeDeleteResponse:
    """Delete knowledge document, cascade relational chunks, and remove vectors (Admin only)."""
    doc_repo = KnowledgeDocumentRepository(session)
    chunk_repo = KnowledgeChunkRepository(session)

    # 1. Check document exists
    doc = await doc_repo.get(document_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge document '{document_id}' not found.",
        )

    # 2. Fetch all chunk IDs to purge from vector store
    chunks = await chunk_repo.list_by_document(document_id)
    chunk_ids_to_purge = [str(c.id) for c in chunks]

    # 3. Purge vectors from VectorStoreService
    if chunk_ids_to_purge:
        try:
            vector_store = get_vector_store()
            vector_store.delete(chunk_ids_to_purge)
            logger.info(
                "Purged %d vectors from vector store for document '%s'",
                len(chunk_ids_to_purge),
                document_id,
            )
        except (RuntimeError, ValueError, KeyError) as exc:
            logger.warning(
                "Failed to purge vectors from store for doc '%s': %s",
                document_id,
                exc,
            )

    # 4. Delete document from database (cascades chunks)
    chunks_count = doc.total_chunks
    deleted = await doc_repo.delete(document_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete knowledge document '{document_id}'.",
        )

    logger.info(
        "Successfully deleted knowledge document '%s' and purged %d chunks",
        document_id,
        chunks_count,
    )

    return KnowledgeDeleteResponse(
        document_id=document_id,
        status="deleted",
        chunks_deleted=chunks_count,
    )


@router.post(
    "/upload",
    response_model=KnowledgeUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index knowledge document",
    description=(
        "Ingests enterprise PDF or Markdown knowledge documents. Validates file size "
        "(capped at 10 MB, N7), content extension, computes SHA-256 digest, and executes "
        "hybrid chunking, entity extraction, and vector embedding indexing (F6)."
    ),
)
async def upload_knowledge_document(
    session: Annotated[AsyncSession, Depends(get_async_session)],
    _: Annotated[TokenPayload, Depends(require_admin)],
    file: Annotated[UploadFile, File(description="Document file (.md, .txt, or .pdf)")],
    doc_id: Annotated[
        str | None,
        Form(
            description="Optional custom document identifier (e.g. compliance:soc2_2026)"
        ),
    ] = None,
    title: Annotated[
        str | None,
        Form(description="Optional custom title for the knowledge document"),
    ] = None,
) -> KnowledgeUploadResponse:
    """Ingest, validate, chunk, embed, and index an uploaded knowledge document."""
    filename = file.filename or "uploaded_document"
    ext = Path(filename).suffix.lower()

    # 1. Validate file extension (N7 allowlist)
    if ext not in ALLOWED_EXTENSIONS:
        logger.warning(
            "Rejected upload with unsupported extension '%s' for filename '%s'",
            ext,
            filename,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file format '{ext}'. Allowed extensions: "
                f"{', '.join(sorted(ALLOWED_EXTENSIONS))} (N7)."
            ),
        )

    # 2. Read content and validate bounds (N7 10 MB limit)
    try:
        content = await file.read()
    except Exception as exc:
        logger.error("Failed to read uploaded file '%s': %s", filename, exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to read uploaded file payload.",
        ) from exc

    if not content or len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file payload is empty.",
        )

    if len(content) > MAX_FILE_SIZE_BYTES:
        logger.warning(
            "Rejected upload exceeding 10 MB size limit (%d bytes) for '%s'",
            len(content),
            filename,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"File size ({len(content)} bytes) exceeds the maximum allowed limit "
                f"of 10 MB ({MAX_FILE_SIZE_BYTES} bytes) (N7)."
            ),
        )

    # 3. Parse document
    metadata: dict[str, str] = {}
    if title:
        metadata["title"] = title

    try:
        doc = DocumentParser.parse_bytes(
            content=content,
            filename=filename,
            doc_id=doc_id,
            metadata=metadata if metadata else None,
        )
        if title:
            doc.title = title
    except Exception as exc:
        logger.error("Document parsing failed for '%s': %s", filename, exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document parsing failed: {exc}",
        ) from exc

    # 4. Execute chunking, entity extraction, embedding, and dual persistence
    indexer = KnowledgeIndexer()
    result = await indexer.index_document(doc, session=session, reindex=True)

    if not result.document:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist knowledge document record.",
        )

    logger.info(
        "Successfully uploaded and indexed knowledge document '%s' (%s) with %d chunks",
        result.document.title,
        result.document.id,
        result.total_chunks,
    )

    return KnowledgeUploadResponse(
        document_id=result.document.id,
        doc_id=doc.doc_id,
        title=result.document.title,
        chunks_created=result.total_chunks,
        sha256=result.document.file_hash,
        file_type=result.document.file_type,
        entities_extracted=result.entities_extracted,
    )
