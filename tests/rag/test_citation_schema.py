"""Comprehensive unit tests for KnowledgeCitation schema and grounding verification (Phase 6 Task P6-1).

Proves F7:
- Standardized KnowledgeCitation schema across all retrieval paths (doc_id, section, content, score)
- Canonical token formatting [DocID:Section]
- Constructor adapters (from_dict, from_vector_hit, from_document_chunk, from_knowledge_chunk)
- Draft text citation token extraction (extract_citation_tokens)
- Grounding verification against available citations (verify_citation_grounding)
"""

import uuid
from typing import Any

import pytest
from pydantic import ValidationError

from backend.app.models.knowledge import KnowledgeChunk
from rag.chunker import DocumentChunk
from rag.citation import (
    KnowledgeCitation,
    extract_citation_tokens,
    verify_citation_grounding,
)


class TestKnowledgeCitationSchema:
    """Unit tests verifying KnowledgeCitation Pydantic schema constraints and properties."""

    def test_valid_instantiation(self) -> None:
        """Verify standard instantiation with required and optional fields."""
        citation = KnowledgeCitation(
            doc_id="compliance:soc2_summary",
            section="scope",
            content="TechOps Corp undergoes annual independent SOC-2 audits.",
            score=0.9542,
            page=1,
            entities={"compliance": ["SOC-2 Type II"]},
        )

        assert citation.doc_id == "compliance:soc2_summary"
        assert citation.section == "scope"
        assert (
            citation.content
            == "TechOps Corp undergoes annual independent SOC-2 audits."
        )
        assert citation.score == 0.9542
        assert citation.page == 1
        assert citation.citation_token == "[compliance:soc2_summary:scope]"
        assert citation.token == "[compliance:soc2_summary:scope]"
        assert citation.entities["compliance"] == ["SOC-2 Type II"]

    def test_score_validation(self) -> None:
        """Verify score must be non-negative."""
        with pytest.raises(ValidationError):
            KnowledgeCitation(
                doc_id="doc1",
                section="sec1",
                content="some content",
                score=-0.1,  # Must be >= 0.0
            )

    def test_non_empty_constraints(self) -> None:
        """Verify doc_id, section, and content cannot be empty strings."""
        with pytest.raises(ValidationError):
            KnowledgeCitation(doc_id="", section="sec", content="c", score=0.5)

        with pytest.raises(ValidationError):
            KnowledgeCitation(doc_id="doc", section="", content="c", score=0.5)

        with pytest.raises(ValidationError):
            KnowledgeCitation(doc_id="doc", section="sec", content="", score=0.5)

    def test_explicit_citation_token_preservation(self) -> None:
        """Verify explicit citation tokens are preserved and cleanly formatted."""
        c1 = KnowledgeCitation(
            doc_id="pricing:enterprise_rate_card",
            section="tier_3",
            content="Tier 3 plan $48,000",
            score=0.99,
            citation="[pricing:enterprise_rate_card:tier_3]",
        )
        assert c1.citation_token == "[pricing:enterprise_rate_card:tier_3]"

        # Even without brackets, citation_token auto-wraps in brackets
        c2 = KnowledgeCitation(
            doc_id="pricing:enterprise_rate_card",
            section="tier_3",
            content="Tier 3 plan $48,000",
            score=0.99,
            citation="pricing:enterprise_rate_card:tier_3",
        )
        assert c2.citation_token == "[pricing:enterprise_rate_card:tier_3]"

    def test_matches_token(self) -> None:
        """Verify token matching is robust and case-insensitive."""
        citation = KnowledgeCitation(
            doc_id="compliance:soc2_summary",
            section="scope",
            content="Annual audits",
            score=0.92,
        )

        assert citation.matches_token("[compliance:soc2_summary:scope]")
        assert citation.matches_token("[COMPLIANCE:SOC2_SUMMARY:SCOPE]")
        assert citation.matches_token("compliance:soc2_summary:scope")
        assert not citation.matches_token("[compliance:soc2_summary:controls]")
        assert not citation.matches_token("[pricing:rate_card:tier_1]")

    def test_from_dict_adapter(self) -> None:
        """Verify constructing citation from generic dictionary representations."""
        raw_dict: dict[str, Any] = {
            "doc_id": "products:catalog",
            "section": "devops_platform",
            "text": "Automates multi-cloud Terraform changes.",
            "score": 0.887,
            "metadata": {
                "source_file": "product_catalog.md",
                "entities": {"products": ["Agentic DevOps Platform"]},
            },
        }

        citation = KnowledgeCitation.from_dict(raw_dict)
        assert citation.doc_id == "products:catalog"
        assert citation.section == "devops_platform"
        assert citation.content == "Automates multi-cloud Terraform changes."
        assert citation.score == 0.887
        assert citation.citation_token == "[products:catalog:devops_platform]"
        assert citation.entities.get("products") == ["Agentic DevOps Platform"]

    def test_from_vector_hit_adapter(self) -> None:
        """Verify constructing citation from VectorStoreService similarity search hits."""
        vector_hit: dict[str, Any] = {
            "id": "point-uuid-1234",
            "text": "Production environments implement AES-256 and TLS 1.3.",
            "metadata": {
                "doc_id": "compliance:soc2_summary",
                "section": "controls",
                "citation": "[compliance:soc2_summary:controls]",
                "entities": {"compliance": ["AES-256", "TLS 1.3"]},
            },
        }

        citation = KnowledgeCitation.from_vector_hit(vector_hit, score=0.91234)
        assert citation.doc_id == "compliance:soc2_summary"
        assert citation.section == "controls"
        assert citation.citation_token == "[compliance:soc2_summary:controls]"
        assert citation.score == 0.9123
        assert "AES-256" in citation.entities.get("compliance", [])

    def test_from_document_chunk_adapter(self) -> None:
        """Verify constructing citation from DocumentChunk instance."""
        chunk = DocumentChunk(
            content="Tier 2 MidMarket ACV $24,000.00 with 4-hour SLA.",
            doc_id="pricing:enterprise_rate_card",
            section="tier_2_midmarket",
            chunk_index=1,
            citation="[pricing:enterprise_rate_card:tier_2_midmarket]",
            metadata={"source": "rate_card.md"},
        )

        citation = KnowledgeCitation.from_document_chunk(chunk, score=0.85)
        assert citation.doc_id == "pricing:enterprise_rate_card"
        assert citation.section == "tier_2_midmarket"
        assert (
            citation.citation_token == "[pricing:enterprise_rate_card:tier_2_midmarket]"
        )
        assert citation.score == 0.85

    def test_from_knowledge_chunk_model_adapter(self) -> None:
        """Verify constructing citation from SQLAlchemy KnowledgeChunk model instance."""
        chunk = KnowledgeChunk(
            id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            document_title="SOC-2 Compliance Summary",
            section_name="okta_scim",
            content="Okta SCIM 2.0 integration for enterprise identity management.",
            chunk_index=2,
            metadata_json={
                "doc_id": "compliance:soc2_summary",
                "citation": "[compliance:soc2_summary:okta_scim]",
                "entities": {"products": ["Okta SCIM"]},
            },
        )

        citation = KnowledgeCitation.from_knowledge_chunk(chunk, score=0.98)
        assert citation.doc_id == "compliance:soc2_summary"
        assert citation.section == "okta_scim"
        assert citation.citation_token == "[compliance:soc2_summary:okta_scim]"
        assert citation.score == 0.98
        assert "Okta SCIM" in citation.entities.get("products", [])


class TestCitationGroundingVerification:
    """Unit tests verifying citation extraction and draft grounding validation (F7)."""

    def test_extract_citation_tokens(self) -> None:
        """Verify extraction of [DocID:Section] patterns from generated text."""
        draft = (
            "Hello VP,\n\n"
            "TechOps Corp undergoes annual independent audits [compliance:soc2_summary:scope]. "
            "Our Enterprise Tier is priced at $48,000 ACV [pricing:enterprise_rate_card:tier_3]. "
            "Identity management is handled natively via SCIM [compliance:soc2_summary:okta_scim]."
        )

        tokens = extract_citation_tokens(draft)
        assert len(tokens) == 3
        assert "[compliance:soc2_summary:scope]" in tokens
        assert "[pricing:enterprise_rate_card:tier_3]" in tokens
        assert "[compliance:soc2_summary:okta_scim]" in tokens

    def test_extract_citation_tokens_empty(self) -> None:
        """Verify text without citations returns empty list."""
        assert extract_citation_tokens("Plain text with no citations.") == []
        assert extract_citation_tokens("") == []

    def test_verify_citation_grounding_success(self) -> None:
        """Verify draft with all valid citations is flagged as grounded."""
        citations = [
            KnowledgeCitation(
                doc_id="compliance:soc2_summary",
                section="scope",
                content="SOC-2 scope",
                score=0.95,
            ),
            KnowledgeCitation(
                doc_id="pricing:enterprise_rate_card",
                section="tier_3",
                content="Tier 3 pricing",
                score=0.90,
            ),
        ]

        draft = (
            "We comply with SOC-2 Type II standards [compliance:soc2_summary:scope]. "
            "Pricing for 800 seats is $48,000 [pricing:enterprise_rate_card:tier_3]."
        )

        is_grounded, resolved, ungrounded = verify_citation_grounding(draft, citations)
        assert is_grounded is True
        assert len(resolved) == 2
        assert len(ungrounded) == 0

    def test_verify_citation_grounding_with_ungrounded_tokens(self) -> None:
        """Verify hallucinated/ungrounded citation tokens cause grounding check to fail."""
        citations = [
            KnowledgeCitation(
                doc_id="compliance:soc2_summary",
                section="scope",
                content="SOC-2 scope",
                score=0.95,
            ),
        ]

        draft = (
            "We comply with SOC-2 [compliance:soc2_summary:scope]. "
            "We also provide free unlimited GPU compute [fictitious:fake_doc:gpu]."
        )

        is_grounded, resolved, ungrounded = verify_citation_grounding(draft, citations)
        assert is_grounded is False
        assert "[compliance:soc2_summary:scope]" in resolved
        assert "[fictitious:fake_doc:gpu]" in ungrounded

    def test_verify_citation_grounding_no_citations(self) -> None:
        """Verify draft with zero citations fails grounding check."""
        citations = [
            KnowledgeCitation(
                doc_id="compliance:soc2_summary",
                section="scope",
                content="SOC-2 scope",
                score=0.95,
            ),
        ]

        is_grounded, resolved, ungrounded = verify_citation_grounding(
            "Draft without citations.", citations
        )
        assert is_grounded is False
        assert resolved == []
        assert ungrounded == []
