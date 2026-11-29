"""Unit tests for document parsers (.md, .txt, .pdf) in Knowledge & RAG Layer (Phase 5 Task P5-2)."""

from pathlib import Path

import pytest
from pypdf import PdfWriter

from rag.parser import DocumentParser, ParsedDocument


def test_parse_markdown_file(tmp_path: Path):
    """Verify parsing a markdown document extracts sections, headers, and metadata."""
    md_file = tmp_path / "soc2_summary.md"
    md_file.write_text(
        "# SOC-2 Type II Certification\n\n"
        "## Scope\nTechOps Corp undergoes annual independent audits for Security and Availability.\n\n"
        "## Controls\nAll production infrastructure is protected with multi-factor authentication.",
        encoding="utf-8",
    )

    doc = DocumentParser.parse_file(md_file, doc_id="compliance:soc2_summary")
    assert isinstance(doc, ParsedDocument)
    assert doc.doc_id == "compliance:soc2_summary"
    assert doc.file_type == "md"
    assert len(doc.sections) == 2
    assert doc.sections[0]["header"] == "Scope"
    assert "TechOps Corp undergoes annual independent audits" in doc.sections[0]["text"]
    assert doc.sections[1]["header"] == "Controls"


def test_parse_plain_text_file(tmp_path: Path):
    """Verify parsing a plain text file preserves paragraphs."""
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text(
        "First paragraph describing platform operations.\n\n"
        "Second paragraph describing incident response procedures.",
        encoding="utf-8",
    )

    doc = DocumentParser.parse_file(txt_file, doc_id="ops_notes")
    assert doc.doc_id == "ops_notes"
    assert doc.file_type == "txt"
    assert len(doc.sections) >= 1
    assert "First paragraph" in doc.text
    assert "Second paragraph" in doc.text


def test_parse_pdf_file(tmp_path: Path):
    """Verify parsing a multi-page PDF document extracts text per page."""
    # Generate a simple 2-page PDF in-memory using pypdf
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_blank_page(width=200, height=200)

    pdf_file = tmp_path / "security_whitepaper.pdf"
    with open(pdf_file, "wb") as f:
        writer.write(f)

    doc = DocumentParser.parse_file(pdf_file, doc_id="security_whitepaper")
    assert doc.doc_id == "security_whitepaper"
    assert doc.file_type == "pdf"
    assert doc.page_count == 2
    assert len(doc.pages) == 2
    assert doc.pages[0]["page_number"] == 1
    assert doc.pages[1]["page_number"] == 2


def test_parse_bytes_in_memory():
    """Verify in-memory byte buffer parsing for document uploads."""
    content = (
        b"# Enterprise Rate Card\n\n## Tier 3\nEnterprise plan starts at $48,000 ACV."
    )
    doc = DocumentParser.parse_bytes(
        content=content,
        filename="enterprise_rate_card.md",
        doc_id="pricing:enterprise_rate_card",
    )
    assert doc.doc_id == "pricing:enterprise_rate_card"
    assert doc.file_type == "md"
    assert "Tier 3" in doc.text


def test_unsupported_file_extension_raises_error(tmp_path: Path):
    """Verify unsupported extensions (.exe, .docx, .zip) raise ValueError."""
    invalid_file = tmp_path / "payload.exe"
    invalid_file.write_bytes(b"binary executable")

    with pytest.raises(ValueError, match="Unsupported file extension"):
        DocumentParser.parse_file(invalid_file)

    with pytest.raises(ValueError, match="Unsupported file extension"):
        DocumentParser.parse_bytes(b"binary", filename="archive.zip")
