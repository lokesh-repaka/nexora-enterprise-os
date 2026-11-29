"""Unit tests for semantic and section-aware chunker in Knowledge & RAG Layer (Phase 5 Task P5-2)."""

from rag.chunker import DocumentChunk, SemanticChunker
from rag.parser import DocumentParser


def test_markdown_section_aware_chunking():
    """Verify markdown chunking generates chunks tagged with section names and exact citations (F6)."""
    raw_md = (
        "# TechOps Corp Security Architecture\n\n"
        "## Scope\n"
        "TechOps Corp undergoes annual independent audits for SOC-2 Type II certification covering Security, "
        "Availability, and Confidentiality trust principles.\n\n"
        "## Controls\n"
        "All employee access enforces mandatory Okta SCIM 2.0 provisioning with hardware-backed MFA keys."
    )
    doc = DocumentParser.parse_bytes(
        content=raw_md.encode("utf-8"),
        filename="soc2_summary.md",
        doc_id="compliance:soc2_summary",
    )

    chunker = SemanticChunker(chunk_size=200, chunk_overlap=40)
    chunks = chunker.chunk_document(doc)

    assert len(chunks) >= 2
    for chunk in chunks:
        assert isinstance(chunk, DocumentChunk)
        assert chunk.doc_id == "compliance:soc2_summary"
        assert chunk.citation.startswith("[compliance:soc2_summary:")
        assert chunk.citation.endswith("]")
        assert chunk.token_count > 0

    # Verify section assignment
    sections = [c.section for c in chunks]
    assert "scope" in sections
    assert "controls" in sections

    # Verify citation format matches golden verification requirement
    scope_chunks = [c for c in chunks if c.section == "scope"]
    assert len(scope_chunks) >= 1
    assert scope_chunks[0].citation == "[compliance:soc2_summary:scope]"


def test_pricing_rate_card_chunking_and_citation():
    """Verify enterprise pricing rate card chunks produce [pricing:enterprise_rate_card:tier_3] citation."""
    pricing_md = (
        "# Enterprise Rate Card\n\n"
        "## Tier 1 Starter\n"
        "Starter plan at $12,000 ACV includes 5 workflow runs per day.\n\n"
        "## Tier 3\n"
        "Tier 3 Enterprise plan starts at $48,000 ACV with dedicated VPC, SOC-2 compliance, and unlimited runs."
    )
    doc = DocumentParser.parse_bytes(
        content=pricing_md.encode("utf-8"),
        filename="enterprise_rate_card.md",
        doc_id="pricing:enterprise_rate_card",
    )

    chunker = SemanticChunker(chunk_size=300, chunk_overlap=50)
    chunks = chunker.chunk_document(doc)

    tier_3_chunks = [c for c in chunks if "tier_3" in c.section]
    assert len(tier_3_chunks) >= 1
    assert tier_3_chunks[0].citation == "[pricing:enterprise_rate_card:tier_3]"
    assert "48,000" in tier_3_chunks[0].content


def test_configurable_chunk_size_and_overlap():
    """Verify chunk size limits and overlap boundaries are respected."""
    long_text = " ".join(
        [f"Sentence {i} describing operational workflow safety." for i in range(100)]
    )
    doc = DocumentParser.parse_bytes(
        content=long_text.encode("utf-8"),
        filename="operations.txt",
        doc_id="ops:manual",
    )

    # Chunk with small size
    small_chunker = SemanticChunker(chunk_size=150, chunk_overlap=30)
    small_chunks = small_chunker.chunk_document(doc)
    assert len(small_chunks) > 5

    for chunk in small_chunks:
        assert (
            len(chunk.content) <= 220
        )  # Allows slight margin for sentence boundary splits


def test_pdf_page_number_preservation():
    """Verify chunks from multi-page documents preserve page numbers."""
    doc = DocumentParser.parse_bytes(
        content=b"Page 1 overview of security controls.",
        filename="whitepaper.txt",
        doc_id="security:whitepaper",
    )
    # Manually add page structure for test
    doc.pages = [
        {"page_number": 1, "text": "Page 1 overview of security controls."},
        {"page_number": 2, "text": "Page 2 detailed audit procedures."},
    ]
    doc.file_type = "pdf"

    chunker = SemanticChunker(chunk_size=200, chunk_overlap=30)
    chunks = chunker.chunk_document(doc)

    assert len(chunks) >= 2
    assert chunks[0].page == 1
    assert chunks[1].page == 2
    assert ":p1]" in chunks[0].citation
    assert ":p2]" in chunks[1].citation


def test_metadata_propagation():
    """Verify parent document metadata propagates to all chunks."""
    doc = DocumentParser.parse_bytes(
        content=b"# Playbook\n## Intake\nProcess email inquiry.",
        filename="playbook.md",
        doc_id="playbooks:intake",
        metadata={"category": "operations", "classification": "internal"},
    )
    chunker = SemanticChunker()
    chunks = chunker.chunk_document(doc)

    assert len(chunks) >= 1
    for chunk in chunks:
        assert chunk.metadata["category"] == "operations"
        assert chunk.metadata["classification"] == "internal"
        assert chunk.metadata["doc_id"] == "playbooks:intake"
