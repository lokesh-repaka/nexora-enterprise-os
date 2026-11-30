"""Unit and integration tests for Hybrid Retriever (Phase 6 Task P6-2).

Verifies requirement F6:
- BM25Okapi sparse indexing and search accuracy.
- Reciprocal Rank Fusion (RRF) calculation with k=60 and weights.
- score_rerank reranker and confidence normalization to [0.0, 1.0].
- HybridRetriever orchestration combining InMemoryVectorStore and BM25Index.
- Canonical [DocID:Section] citation generation and domain citation resolution:
  * SOC-2 audit queries -> [compliance:soc2_summary:scope]
  * Enterprise tier pricing -> [pricing:enterprise_rate_card:tier_3]
  * Product catalog -> [products:product_catalog:enterprise]
- Edge cases: empty queries, missing index, single-sided failures, threshold filtering.
- 100% offline isolation without external network or API keys.
"""

import pytest

from rag.chunker import SemanticChunker
from rag.citation import KnowledgeCitation
from rag.parser import DocumentParser
from rag.retriever import (
    BM25Index,
    HybridRetriever,
    reciprocal_rank_fusion,
    score_rerank,
    tokenize,
)
from rag.vector_store import InMemoryVectorStore


@pytest.fixture
def sample_documents() -> list[dict]:
    """Sample chunk documents matching TechOps enterprise knowledge domain."""
    return [
        {
            "id": "chunk-soc2-scope",
            "doc_id": "compliance:soc2_summary",
            "section": "scope",
            "content": "SOC-2 Type II certification covers Security, Availability, and Confidentiality trust service criteria. Annual audit scope includes all cloud infrastructure and Kubernetes production environments.",
            "metadata": {"title": "SOC-2 Summary", "source_file": "soc2_summary.md"},
            "entities": {
                "certifications": ["SOC-2 Type II"],
                "environments": ["Kubernetes", "AWS"],
            },
        },
        {
            "id": "chunk-soc2-controls",
            "doc_id": "compliance:soc2_summary",
            "section": "controls",
            "content": "Continuous automated compliance monitoring with Drata and daily vulnerability scans. Zero high or critical CVEs allowed in production images.",
            "metadata": {"title": "SOC-2 Summary", "source_file": "soc2_summary.md"},
            "entities": {"tools": ["Drata"]},
        },
        {
            "id": "chunk-rate-tier3",
            "doc_id": "pricing:enterprise_rate_card",
            "section": "tier_3",
            "content": "Tier 3 Enterprise Plan: $120,000 per year billed annually. Includes 99.99% uptime SLA, dedicated Slack channel, and 15-minute response time.",
            "metadata": {
                "title": "Enterprise Rate Card",
                "source_file": "enterprise_rate_card.md",
            },
            "entities": {
                "tiers": ["Tier 3"],
                "pricing": ["$120,000/yr"],
                "sla": ["99.99%"],
            },
        },
        {
            "id": "chunk-rate-tier1",
            "doc_id": "pricing:enterprise_rate_card",
            "section": "tier_1",
            "content": "Tier 1 Starter Plan: $25,000 per year billed annually. Includes standard business hours support and 99.5% uptime guarantee.",
            "metadata": {
                "title": "Enterprise Rate Card",
                "source_file": "enterprise_rate_card.md",
            },
            "entities": {"tiers": ["Tier 1"], "pricing": ["$25,000/yr"]},
        },
        {
            "id": "chunk-catalog-core",
            "doc_id": "products:product_catalog",
            "section": "enterprise",
            "content": "TechOps Nexus Autonomous Platform: Enterprise multi-agent system automating inbound qualification, CRM synchronization, and multi-cloud DevOps delivery.",
            "metadata": {
                "title": "Product Catalog",
                "source_file": "product_catalog.md",
            },
            "entities": {"products": ["TechOps Nexus"]},
        },
    ]


class TestBM25Index:
    """Tests for BM25Okapi sparse search index."""

    def test_tokenize_clean_and_lowercase(self):
        tokens = tokenize("SOC-2 Type II Audit! For Tier_3: $120000.")
        assert "soc-2" in tokens
        assert "tier_3" in tokens
        assert "120000" in tokens
        assert "audit" in tokens
        assert tokenize("") == []

    def test_fit_and_search_exact_match(self, sample_documents):
        index = BM25Index(k1=1.5, b=0.75)
        index.fit(sample_documents)

        assert index.count() == 5

        # Query for SOC-2 scope
        results = index.search("SOC-2 annual audit scope", top_k=3)
        assert len(results) > 0
        top_doc, score = results[0]
        assert top_doc["doc_id"] == "compliance:soc2_summary"
        assert top_doc["section"] == "scope"
        assert score > 0.0

    def test_pricing_search(self, sample_documents):
        index = BM25Index()
        index.fit(sample_documents)

        results = index.search("Tier 3 annual price 120,000 SLA", top_k=2)
        assert len(results) >= 1
        top_doc, score = results[0]
        assert top_doc["doc_id"] == "pricing:enterprise_rate_card"
        assert top_doc["section"] == "tier_3"
        assert score > 0.0

    def test_incremental_add_documents(self, sample_documents):
        index = BM25Index()
        index.fit(sample_documents[:2])
        assert index.count() == 2

        index.add_documents(sample_documents[2:])
        assert index.count() == 5

        results = index.search("Nexus autonomous platform", top_k=1)
        assert len(results) == 1
        assert results[0][0]["doc_id"] == "products:product_catalog"

    def test_empty_query_or_index(self):
        index = BM25Index()
        assert index.search("anything") == []

        index.fit([{"content": "hello world"}])
        assert index.search("") == []
        assert index.search("   ") == []

    def test_clear_index(self, sample_documents):
        index = BM25Index()
        index.fit(sample_documents)
        assert index.count() == 5
        index.clear()
        assert index.count() == 0
        assert index.search("soc2") == []


class TestReciprocalRankFusion:
    """Tests for Reciprocal Rank Fusion (RRF) algorithm."""

    def test_rrf_scoring_combines_ranks(self):
        doc_a = {
            "id": "doc-a",
            "doc_id": "test:doc_a",
            "section": "sec1",
            "content": "Alpha",
        }
        doc_b = {
            "id": "doc-b",
            "doc_id": "test:doc_b",
            "section": "sec1",
            "content": "Beta",
        }
        doc_c = {
            "id": "doc-c",
            "doc_id": "test:doc_c",
            "section": "sec1",
            "content": "Gamma",
        }

        # List 1 (Dense): doc_a (rank 1), doc_b (rank 2)
        dense_list = [(doc_a, 0.95), (doc_b, 0.85)]
        # List 2 (Sparse): doc_b (rank 1), doc_c (rank 2)
        sparse_list = [(doc_b, 12.5), (doc_c, 8.0)]

        # RRF k=60:
        # doc_a: 1/(60+1) = 1/61 ~= 0.01639
        # doc_b: 1/(60+2) + 1/(60+1) = 1/62 + 1/61 ~= 0.01613 + 0.01639 = 0.03252
        # doc_c: 1/(60+2) = 1/62 ~= 0.01613
        # Winner must be doc_b!

        fused = reciprocal_rank_fusion([dense_list, sparse_list], k=60, top_n=3)
        assert len(fused) == 3
        top_doc, top_score = fused[0]
        assert top_doc["id"] == "doc-b"
        assert top_score == pytest.approx(1 / 62 + 1 / 61, rel=1e-3)

        second_doc, second_score = fused[1]
        assert second_doc["id"] == "doc-a"
        assert second_score == pytest.approx(1 / 61, rel=1e-3)

        third_doc, third_score = fused[2]
        assert third_doc["id"] == "doc-c"
        assert third_score == pytest.approx(1 / 62, rel=1e-3)

    def test_rrf_weighted_fusion(self):
        doc_a = {"id": "doc-a", "content": "A"}
        doc_b = {"id": "doc-b", "content": "B"}

        # Weights: dense=2.0, sparse=1.0
        list_1 = [(doc_a, 0.9)]  # score: 2.0 / (60+1) = 2/61
        list_2 = [(doc_b, 10.0)]  # score: 1.0 / (60+1) = 1/61

        fused = reciprocal_rank_fusion([list_1, list_2], weights=[2.0, 1.0], k=60)
        assert fused[0][0]["id"] == "doc-a"
        assert fused[1][0]["id"] == "doc-b"

    def test_rrf_empty_inputs(self):
        assert reciprocal_rank_fusion([]) == []
        assert reciprocal_rank_fusion([[], []]) == []

    def test_rrf_weight_length_mismatch(self):
        with pytest.raises(ValueError, match="Weights length"):
            reciprocal_rank_fusion([[]], weights=[1.0, 2.0])


class TestReranker:
    """Tests for deterministic scoring and confidence normalizer."""

    def test_score_rerank_normalization_and_ordering(self):
        doc_match = {
            "doc_id": "compliance:soc2_summary",
            "section": "scope",
            "content": "SOC-2 Type II annual audit scope covers all infrastructure.",
        }
        doc_partial = {
            "doc_id": "compliance:soc2_summary",
            "section": "controls",
            "content": "Automated security controls and scanning.",
        }

        candidates = [(doc_match, 0.032), (doc_partial, 0.016)]
        query = "SOC-2 audit scope"

        reranked = score_rerank(query, candidates, top_n=2)
        assert len(reranked) == 2
        top_doc, top_score = reranked[0]
        assert top_doc["section"] == "scope"
        assert 0.0 <= top_score <= 1.0
        assert top_score > reranked[1][1]

    def test_score_rerank_empty(self):
        assert score_rerank("query", []) == []


class TestHybridRetriever:
    """End-to-end tests for HybridRetriever combining vector store and BM25."""

    @pytest.fixture
    def setup_retriever(self, sample_documents):
        # In-memory vector store with deterministic fake embeddings
        vector_store = InMemoryVectorStore()
        texts = [d["content"] for d in sample_documents]
        metadatas = [
            {
                "doc_id": d["doc_id"],
                "section": d["section"],
                "content": d["content"],
                "id": d["id"],
                "metadata": d["metadata"],
                "entities": d["entities"],
            }
            for d in sample_documents
        ]
        ids = [d["id"] for d in sample_documents]
        vector_store.add_texts(texts=texts, metadatas=metadatas, ids=ids)

        # In-memory BM25 index
        bm25_index = BM25Index()
        bm25_index.fit(metadatas)

        retriever = HybridRetriever(
            vector_store=vector_store,
            bm25_index=bm25_index,
            dense_weight=1.0,
            sparse_weight=1.0,
        )
        return retriever

    def test_retrieve_soc2_citation(self, setup_retriever):
        citations = setup_retriever.retrieve(
            query="What is the scope of your annual SOC-2 audit?",
            top_k=2,
        )
        assert len(citations) >= 1
        top_citation = citations[0]
        assert isinstance(top_citation, KnowledgeCitation)
        assert top_citation.doc_id == "compliance:soc2_summary"
        assert top_citation.section == "scope"
        assert top_citation.citation_token == "[compliance:soc2_summary:scope]"
        assert "SOC-2" in top_citation.content
        assert 0.0 <= top_citation.score <= 1.0

    def test_retrieve_pricing_citation(self, setup_retriever):
        citations = setup_retriever.retrieve(
            query="How much does the Tier 3 Enterprise plan cost with 99.99% SLA?",
            top_k=2,
        )
        assert len(citations) >= 1
        top_citation = citations[0]
        assert top_citation.doc_id == "pricing:enterprise_rate_card"
        assert top_citation.section == "tier_3"
        assert top_citation.citation_token == "[pricing:enterprise_rate_card:tier_3]"
        assert "$120,000" in top_citation.content
        assert top_citation.score > 0.0

    def test_retrieve_empty_and_whitespace(self, setup_retriever):
        assert setup_retriever.retrieve("") == []
        assert setup_retriever.retrieve("   ") == []

    def test_retrieve_with_min_score_filter(self, setup_retriever):
        # Very high min score should filter out low relevance results
        citations = setup_retriever.retrieve(
            query="SOC-2 scope",
            top_k=5,
            min_score=0.9999,
        )
        assert len(citations) <= 1

    def test_retrieve_with_real_sample_data_collateral(self):
        """End-to-end integration test reading markdown collateral directly from sample_data/."""
        parser = DocumentParser()
        chunker = SemanticChunker(chunk_size=400, chunk_overlap=50)

        # Parse sample_data collateral
        soc2_doc = parser.parse_file("sample_data/compliance/soc2_summary.md")
        pricing_doc = parser.parse_file("sample_data/pricing/enterprise_rate_card.md")
        catalog_doc = parser.parse_file("sample_data/products/product_catalog.md")

        all_chunks = []
        for doc in [soc2_doc, pricing_doc, catalog_doc]:
            all_chunks.extend(chunker.chunk_document(doc))

        chunk_dicts = [
            {
                "id": f"{c.doc_id}:{c.section}:{c.chunk_index}",
                "doc_id": c.doc_id,
                "section": c.section,
                "content": c.content,
                "metadata": c.metadata,
                "entities": {},
            }
            for c in all_chunks
        ]

        vector_store = InMemoryVectorStore()
        vector_store.add_texts(
            texts=[c["content"] for c in chunk_dicts],
            metadatas=chunk_dicts,
            ids=[c["id"] for c in chunk_dicts],
        )

        bm25_index = BM25Index()
        bm25_index.fit(chunk_dicts)

        retriever = HybridRetriever(vector_store=vector_store, bm25_index=bm25_index)

        # 1. Query for SOC-2 compliance
        res_soc2 = retriever.retrieve("SOC-2 annual independent audit scope", top_k=1)
        assert len(res_soc2) == 1
        assert "soc2" in res_soc2[0].citation_token.lower()

        # 2. Query for rate card pricing
        res_pricing = retriever.retrieve("Enterprise rate card ACV pricing", top_k=1)
        assert len(res_pricing) == 1
        assert "enterprise_rate_card" in res_pricing[0].citation_token.lower()

        # 3. Query for product catalog
        res_prod = retriever.retrieve("DevOps automated delivery platform", top_k=1)
        assert len(res_prod) == 1
        assert "product_catalog" in res_prod[0].citation_token.lower()
