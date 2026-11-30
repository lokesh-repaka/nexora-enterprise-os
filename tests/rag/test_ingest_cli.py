"""Unit and integration tests for make ingest CLI and run_ingest pipeline (Phase 5 Task P5-4).

Proves F6 & N7:
- Recursive discovery of .md, .txt, .pdf documents in target directory
- Execution of KnowledgeIndexer across all discovered documents
- Database persistence and vector store population
- Formatting and rendering of ingest summary table
- Error handling for missing directories and empty folders
"""

from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from rag.ingest import async_main, print_ingest_summary, run_ingest

SAMPLE_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "sample_data"


class TestKnowledgeIngestCLI:
    """Tests for run_ingest and CLI commands."""

    @pytest.mark.asyncio
    async def test_run_ingest_sample_data(self, sqlite_session: AsyncSession) -> None:
        """Verify run_ingest discovers and indexes all sample documents in sample_data/."""
        assert SAMPLE_DATA_DIR.exists()

        results = await run_ingest(
            data_dir=SAMPLE_DATA_DIR,
            session=sqlite_session,
            reindex=True,
        )

        # Discovers all markdown files in sample_data/ (including hostile_vendor_note.md)
        assert len(results) >= 3

        doc_titles = [r.document.title for r in results if r.document]
        assert "SOC-2 Compliance Summary" in doc_titles
        assert "Enterprise Rate Card" in doc_titles
        assert "TechOps Corp Product Catalog" in doc_titles

        total_chunks = sum(r.total_chunks for r in results)
        assert total_chunks >= 8

        for r in results:
            assert r.document is not None
            assert len(r.document.file_hash) == 64
            assert r.total_chunks > 0
            assert len(r.vector_ids) == r.total_chunks

    @pytest.mark.asyncio
    async def test_run_ingest_nonexistent_directory_raises(
        self, sqlite_session: AsyncSession
    ) -> None:
        """Verify passing a non-existent directory raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError, match="not found"):
            await run_ingest(
                data_dir="/path/to/definitely/nonexistent/directory",
                session=sqlite_session,
            )

    @pytest.mark.asyncio
    async def test_run_ingest_empty_directory_returns_empty_list(
        self, tmp_path: Path, sqlite_session: AsyncSession
    ) -> None:
        """Verify scanning an empty directory returns an empty list without error."""
        results = await run_ingest(data_dir=tmp_path, session=sqlite_session)
        assert results == []

    def test_print_ingest_summary_renders(
        self, capsys: pytest.CaptureFixture[str], sqlite_session: AsyncSession
    ) -> None:
        """Verify print_ingest_summary prints formatted output table without error."""
        import asyncio

        results = asyncio.run(
            run_ingest(
                data_dir=SAMPLE_DATA_DIR,
                session=sqlite_session,
                reindex=True,
            )
        )
        print_ingest_summary(results)
        captured = capsys.readouterr()
        assert "NEXORA KNOWLEDGE INGESTION SUMMARY" in captured.out
        assert "SOC-2 Compliance Summary" in captured.out
        assert f"Total Documents: {len(results)}" in captured.out

    @pytest.mark.asyncio
    async def test_async_main_cli_execution(self) -> None:
        """Verify CLI entrypoint async_main executes and returns 0 exit code."""
        code = await async_main(["--dir", str(SAMPLE_DATA_DIR)])
        assert code == 0
