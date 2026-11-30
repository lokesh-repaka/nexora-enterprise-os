"""CLI and programmatic knowledge ingestion engine for make ingest (Phase 5 Task P5-4).

Recursively discovers and ingests enterprise collateral, compliance documents,
and pricing rate cards from sample_data/ into SQLite/PostgreSQL knowledge tables
and VectorStoreService.
Runs 100% offline with zero live network or cloud dependencies.
"""

import argparse
import asyncio
import sys
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_sessionmaker, init_db
from backend.app.core.logging import get_logger, setup_logging
from rag.indexer import IndexingResult, KnowledgeIndexer
from rag.parser import DocumentParser

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS: set[str] = {".md", ".txt", ".pdf"}
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "sample_data"


async def run_ingest(
    data_dir: Path | str | None = None,
    session: AsyncSession | None = None,
    reindex: bool = True,
) -> list[IndexingResult]:
    """Ingest all supported documents found in data_dir into DB and vector store.

    Args:
        data_dir: Root directory to scan for knowledge documents. Defaults to sample_data/.
        session: Active AsyncSession or None to create an isolated session.
        reindex: Whether to re-index documents if already present.

    Returns:
        List of IndexingResult objects representing ingested documents and chunks.
    """
    root_path = Path(data_dir or DEFAULT_DATA_DIR).resolve()
    if not root_path.exists():
        logger.error("Data directory does not exist: %s", root_path)
        raise FileNotFoundError(f"Knowledge data directory not found: {root_path}")

    # Discover all candidate documents with allowed extensions
    files: list[Path] = []
    for ext in sorted(SUPPORTED_EXTENSIONS):
        files.extend(root_path.rglob(f"*{ext}"))
    files = sorted(files)

    if not files:
        logger.warning(
            "No supported knowledge documents (.md, .txt, .pdf) found in %s", root_path
        )
        return []

    logger.info(
        "Discovered %d candidate knowledge document(s) in %s", len(files), root_path
    )

    async def _execute_ingest(s: AsyncSession) -> list[IndexingResult]:
        indexer = KnowledgeIndexer()
        parser = DocumentParser()
        results: list[IndexingResult] = []

        for file_path in files:
            # Build clean hierarchical doc_id based on relative directory structure
            rel_path = file_path.relative_to(root_path)
            parts = rel_path.parts
            if len(parts) > 1:
                # e.g., compliance/soc2_summary.md -> compliance:soc2_summary
                doc_id = f"{parts[0]}:{file_path.stem}"
            else:
                doc_id = file_path.stem

            logger.info("Ingesting file: %s (doc_id=%s)", rel_path, doc_id)
            res = await indexer.index_file(
                file_path=file_path,
                session=s,
                reindex=reindex,
                doc_id=doc_id,
                parser=parser,
            )
            results.append(res)

        return results

    if session is not None:
        return await _execute_ingest(session)

    # Initialize tables and manage dedicated session
    await init_db()
    session_factory = get_sessionmaker()
    async with session_factory() as new_session:
        return await _execute_ingest(new_session)


def print_ingest_summary(results: Sequence[IndexingResult]) -> None:
    """Print an aligned terminal table summarizing the ingestion outcome."""
    print("\n" + "=" * 80)
    print(" NEXORA KNOWLEDGE INGESTION SUMMARY (Phase 5 Task P5-4)")
    print("=" * 80)
    print(
        f"{'Document Title':<34} | {'Type':<6} | {'Chunks':<6} | {'Hash (First 12)':<14} | {'Doc ID'}"
    )
    print("-" * 80)

    total_chunks = 0
    for r in results:
        if r.document:
            total_chunks += r.total_chunks
            title_trunc = (
                (r.document.title[:31] + "...")
                if len(r.document.title) > 34
                else r.document.title
            )
            hash_abbr = r.document.file_hash[:12] if r.document.file_hash else "n/a"
            doc_id_val = (
                r.chunks[0].metadata_json.get("doc_id", "unknown")
                if r.chunks
                else "empty"
            )
            print(
                f"{title_trunc:<34} | {r.document.file_type:<6} | {r.total_chunks:<6} | {hash_abbr:<14} | {doc_id_val}"
            )

    print("-" * 80)
    print(f"Total Documents: {len(results):<16} Total Chunks: {total_chunks}")
    print("=" * 80 + "\n")


async def async_main(argv: list[str] | None = None) -> int:
    """Async CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Ingest enterprise collateral into NEXORA knowledge base (make ingest).",
    )
    parser.add_argument(
        "--dir",
        type=str,
        default=str(DEFAULT_DATA_DIR),
        help="Path to folder containing knowledge documents (default: sample_data/)",
    )
    parser.add_argument(
        "--no-reindex",
        action="store_true",
        help="Skip documents whose SHA-256 hash is already indexed",
    )
    args = parser.parse_args(argv)

    setup_logging(level="INFO")
    logger.info("Starting knowledge ingestion from: %s", args.dir)

    results = await run_ingest(
        data_dir=args.dir,
        reindex=not args.no_reindex,
    )
    print_ingest_summary(results)
    return 0


def main() -> None:
    """Synchronous CLI entry point for python -m rag.ingest."""
    try:
        sys.exit(asyncio.run(async_main()))
    except Exception:
        logger.exception("Ingestion failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
