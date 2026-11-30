"""Knowledge Base and RAG Ingestion API endpoints (Phase 5 Task P5-4).

Implements POST /api/v1/knowledge/upload with strict RBAC (admin only),
file size enforcement (capped at 10 MB, N7), extension allowlist (.md, .txt, .pdf),
and automated hybrid chunking and embedding indexing (F6).
"""

from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_async_session
from backend.app.core.logging import get_logger
from backend.app.core.security import TokenPayload, require_admin
from backend.app.schemas.knowledge import KnowledgeUploadResponse
from rag.indexer import KnowledgeIndexer
from rag.parser import DocumentParser

logger = get_logger(__name__)

router = APIRouter(prefix="/knowledge", tags=["Knowledge & RAG"])

# Strict security boundaries (N7)
MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB cap
ALLOWED_EXTENSIONS: set[str] = {".md", ".txt", ".pdf"}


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
