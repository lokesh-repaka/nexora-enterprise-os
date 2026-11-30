"""Unit and integration tests for KNOWLEDGE_GAP detection (Phase 6 Task P6-3).

Verifies requirement F7:
- RetrievalResult schema with citations, top_score, has_knowledge_gap, and gap_reason.
- Top-k similarity score thresholding against min_similarity_threshold (default 0.70 / configurable).
- Automatic flagging of KNOWLEDGE_GAP when:
  * Hybrid retrieval returns zero citations.
  * Top citation score is strictly below similarity threshold.
  * Query is empty or entirely unindexed/out-of-domain knowledge.
- Pricing claim protection:
  * Verifies pricing inquiries against official rate card.
  * Flags KNOWLEDGE_GAP and blocks ungrounded claims when requested pricing tier is missing.
- Response draft claim grounding and blocking:
  * detect_and_block_ungrounded_claims(draft_text, citations, gap_flag).
  * Automatically removes or flags ungrounded factual statements and citations.
- Retrieval gating:
  * HybridRetriever.retrieve_with_gap_check() provides a single reliable API.
- 100% offline isolation without external network or API keys.
"""

import pytest

from rag.citation import KnowledgeCitation
from rag.retriever import (
    BM25Index,
    HybridRetriever,
    RetrievalResult,
    detect_and_block_ungrounded_claims,
)
from rag.vector_store import InMemoryVectorStore


@pytest.fixture
def rate_card_and_soc2_retriever() -> HybridRetriever:
    """Fixture with official rate card and SOC2 collateral indexed."""
    docs = [
        {
            "id": "pricing:enterprise_rate_card:tier_1_starter",
            "doc_id": "pricing:enterprise_rate_card",
            "section": "tier_1_starter",
            "content": "The Starter tier is designed for early-stage teams evaluating autonomous triage operations:\n- Base Annual Contract Value (ACV): $12,000.00\n- Up to 100 workflow executions per month\n- Shared cloud tenant infrastructure\n- Email-only support with 24-hour SLA",
            "metadata": {
                "title": "Enterprise Rate Card",
                "source_file": "enterprise_rate_card.md",
            },
            "entities": {"tiers": ["Tier 1 Starter"], "pricing": ["$12,000.00"]},
        },
        {
            "id": "pricing:enterprise_rate_card:tier_3",
            "doc_id": "pricing:enterprise_rate_card",
            "section": "tier_3",
            "content": "The Enterprise tier is built for large organizations (> 500 headcount) requiring dedicated governance and compliance:\n- Base Annual Contract Value (ACV): $48,000.00\n- Unlimited autonomous workflow executions\n- Dedicated AWS/Azure/GCP VPC deployment option with single-tenant isolation\n- Full SOC-2 Type II report access and custom BAA / DPA execution",
            "metadata": {
                "title": "Enterprise Rate Card",
                "source_file": "enterprise_rate_card.md",
            },
            "entities": {"tiers": ["Tier 3"], "pricing": ["$48,000.00"]},
        },
        {
            "id": "compliance:soc2_summary:scope",
            "doc_id": "compliance:soc2_summary",
            "section": "scope",
            "content": "TechOps Corp undergoes an annual independent SOC-2 Type II audit conducted by an AICPA-accredited CPA firm. The audit scope evaluates the design and operating effectiveness of controls relevant to the Trust Services Criteria of Security, Availability, and Confidentiality.",
            "metadata": {"title": "SOC-2 Summary", "source_file": "soc2_summary.md"},
            "entities": {"certifications": ["SOC-2 Type II"]},
        },
    ]

    vector_store = InMemoryVectorStore()
    vector_store.add_texts(
        texts=[str(d["content"]) for d in docs],
        metadatas=docs,
        ids=[str(d["id"]) for d in docs],
    )

    bm25_index = BM25Index()
    bm25_index.fit(docs)

    return HybridRetriever(vector_store=vector_store, bm25_index=bm25_index)


class TestKnowledgeGapDetection:
    """Tests for KNOWLEDGE_GAP detection on retrieval results."""

    def test_retrieval_result_success_no_gap(self, rate_card_and_soc2_retriever):
        result = rate_card_and_soc2_retriever.retrieve_with_gap_check(
            query="What is the base ACV for Tier 3 Enterprise plan?",
            top_k=2,
            min_similarity_threshold=0.60,
        )

        assert isinstance(result, RetrievalResult)
        assert result.has_knowledge_gap is False
        assert result.gap_reason is None
        assert len(result.citations) >= 1
        assert result.top_score >= 0.60
        assert result.citations[0].doc_id == "pricing:enterprise_rate_card"
        assert result.citations[0].section == "tier_3"

    def test_retrieval_result_gap_when_no_hits_or_out_of_domain(
        self, rate_card_and_soc2_retriever
    ):
        # Query completely outside indexed knowledge (e.g. quantum crypto or dental insurance)
        result = rate_card_and_soc2_retriever.retrieve_with_gap_check(
            query="What dental insurance and orthodontic plans does TechOps provide to contractors in Antarctica?",
            top_k=2,
            min_similarity_threshold=0.70,
        )

        assert isinstance(result, RetrievalResult)
        assert result.has_knowledge_gap is True
        assert result.gap_reason is not None
        assert (
            "similarity score" in result.gap_reason.lower()
            or "no matching knowledge" in result.gap_reason.lower()
        )
        # Even if low scoring candidates were reranked, citations should either be empty or flagged with gap
        assert result.top_score < 0.70

    def test_retrieval_result_gap_on_empty_query(self, rate_card_and_soc2_retriever):
        result = rate_card_and_soc2_retriever.retrieve_with_gap_check(
            query="",
            top_k=2,
        )

        assert result.has_knowledge_gap is True
        assert result.citations == []
        assert result.top_score == 0.0
        assert "empty query" in result.gap_reason.lower()

    def test_retrieval_result_gap_on_high_threshold(self, rate_card_and_soc2_retriever):
        # Setting an impossible similarity threshold (e.g. 0.99) triggers KNOWLEDGE_GAP
        result = rate_card_and_soc2_retriever.retrieve_with_gap_check(
            query="SOC-2 audit scope and compliance report",
            top_k=2,
            min_similarity_threshold=0.99,
        )

        assert result.has_knowledge_gap is True
        assert result.top_score < 0.99
        assert "below confidence threshold" in result.gap_reason.lower()


class TestPricingClaimProtectionAndUngroundedBlocking:
    """Tests verifying F7 requirement: never invent pricing or ungrounded factual claims."""

    def test_block_ungrounded_claims_when_gap_flag_is_true(self):
        draft_text = (
            "Thank you for contacting TechOps. Our Tier 4 Global Megacorp plan is $500,000 annually. "
            "We have full SOC-2 Type III compliance [compliance:soc2_summary:scope]."
        )
        citations = []  # No citations

        sanitized, blocked_claims = detect_and_block_ungrounded_claims(
            draft_text=draft_text,
            citations=citations,
            has_knowledge_gap=True,
        )

        assert len(blocked_claims) > 0
        assert "KNOWLEDGE_GAP" in blocked_claims[0]
        # Ungrounded citation token [compliance:soc2_summary:scope] should be excised or warned
        assert (
            "[compliance:soc2_summary:scope]" not in sanitized
            or "UNGROUNDED" in sanitized
        )

    def test_pass_grounded_claims_with_valid_citations(self):
        citation = KnowledgeCitation(
            doc_id="pricing:enterprise_rate_card",
            section="tier_3",
            content="Base Annual Contract Value (ACV): $48,000.00",
            score=0.88,
        )
        draft_text = (
            "Our Enterprise tier is $48,000.00 base ACV [pricing:enterprise_rate_card:tier_3]. "
            "Please let us know if you'd like to schedule a call."
        )

        sanitized, blocked_claims = detect_and_block_ungrounded_claims(
            draft_text=draft_text,
            citations=[citation],
            has_knowledge_gap=False,
        )

        assert blocked_claims == []
        assert "[pricing:enterprise_rate_card:tier_3]" in sanitized

    def test_block_unsupported_citation_token_in_draft(self):
        citation = KnowledgeCitation(
            doc_id="compliance:soc2_summary",
            section="scope",
            content="SOC-2 Type II audit report.",
            score=0.92,
        )
        # Draft includes a fake citation not in the retrieved list
        draft_text = (
            "We adhere to strict compliance [compliance:soc2_summary:scope], "
            "and our ISO-27001 certification is active [compliance:iso27001:general]."
        )

        sanitized, blocked = detect_and_block_ungrounded_claims(
            draft_text=draft_text,
            citations=[citation],
            has_knowledge_gap=False,
        )

        assert len(blocked) >= 1
        assert any("compliance:iso27001:general" in b for b in blocked)
        # Ensure the hallucinated citation is neutralized
        assert "[compliance:iso27001:general]" not in sanitized
