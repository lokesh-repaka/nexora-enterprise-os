"""Comprehensive offline test suite for Entity Extraction & Knowledge Ingest (Phase 5 Task P5-3).

Proves F6: Extracts named entities, computes 1536-dim embeddings, stores chunks in
relational SQLite knowledge_chunks and VectorStoreService with citations [DocID:Section].
Runs 100% offline with zero external network or LLM dependencies.
"""

from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.llm import FakeEmbeddings
from backend.app.repositories.knowledge import (
    KnowledgeChunkRepository,
    KnowledgeDocumentRepository,
)
from rag.chunker import DocumentChunk
from rag.entity_extractor import (
    EntityExtractor,
    ExtractedEntities,
    default_entity_extractor,
)
from rag.indexer import KnowledgeIndexer
from rag.vector_store import InMemoryVectorStore

SAMPLE_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "sample_data"


class TestEntityExtractor:
    """Unit tests verifying deterministic entity extraction across domains."""

    def test_empty_and_minimal_text(self) -> None:
        """Verify empty and whitespace inputs return clean empty containers."""
        extractor = EntityExtractor()
        res = extractor.extract("")
        assert isinstance(res, ExtractedEntities)
        assert res.products == []
        assert res.all_entities() == []

        res_dict = extractor.extract_entities("   \n\t  ")
        assert res_dict["products"] == []
        assert res_dict["all_entities"] == []

    def test_compliance_entity_extraction(self) -> None:
        """Verify compliance certifications and security controls are identified."""
        text = (
            "TechOps Corp undergoes an annual independent SOC-2 Type II audit. "
            "Production environments implement MFA with FIDO2/WebAuthn hardware tokens, "
            "AES-256 encryption at rest, and TLS 1.3 in transit. "
            "Native Okta SCIM 2.0 integration enforces RBAC with SAML 2.0 and OIDC SSO."
        )
        extractor = EntityExtractor()
        entities = extractor.extract(text)

        assert "SOC-2 Type II" in entities.compliance
        assert "MFA" in entities.compliance
        assert "FIDO2/WebAuthn" in entities.compliance
        assert "AES-256" in entities.compliance
        assert "TLS 1.3" in entities.compliance
        assert "SCIM 2.0" in entities.compliance
        assert "SAML 2.0" in entities.compliance
        assert "OIDC" in entities.compliance
        assert "SSO" in entities.compliance
        assert "RBAC" in entities.compliance

        # Verify Okta SCIM is also captured as a product
        assert "Okta SCIM" in entities.products

    def test_rate_card_entity_extraction(self) -> None:
        """Verify pricing tiers, SLAs, monetary values, and guarantees are extracted."""
        text = (
            "Tier 1 Starter: Base Annual Contract Value (ACV) of $12,000.00 with 24-hour SLA. "
            "Tier 2 MidMarket: ACV $24,000.00 with Salesforce, HubSpot, and 4-hour SLA. "
            "Tier 3 Enterprise: ACV $48,000.00 with unlimited autonomous workflow executions, "
            "dedicated AWS/Azure/GCP VPC deployment, and 99.9% uptime SLA with 1-hour critical response."
        )
        extractor = default_entity_extractor
        entities = extractor.extract(text)

        # Pricing tiers
        assert "Tier 1 Starter" in entities.pricing_tiers
        assert "Tier 2 MidMarket" in entities.pricing_tiers
        assert "Tier 3 Enterprise" in entities.pricing_tiers
        assert "ACV" in entities.pricing_tiers

        # Monetary values
        assert "$12,000.00" in entities.monetary
        assert "$24,000.00" in entities.monetary
        assert "$48,000.00" in entities.monetary

        # Products
        assert "Salesforce" in entities.products
        assert "HubSpot" in entities.products

        # Infrastructure
        assert "AWS" in entities.infrastructure
        assert "Azure" in entities.infrastructure
        assert "GCP" in entities.infrastructure
        assert "VPC" in entities.infrastructure

        # SLAs
        assert "24-hour SLA" in entities.slas
        assert "4-hour SLA" in entities.slas
        assert "99.9% uptime" in entities.slas
        assert "1-hour critical response" in entities.slas
        assert "Unlimited workflow executions" in entities.slas

    def test_product_catalog_entity_extraction(self) -> None:
        """Verify product catalog entities are extracted."""
        text = (
            "The Autonomous Operations Agent automates customer inquiries end-to-end "
            "using Salesforce and Tavily. The Agentic DevOps Platform manages Terraform "
            "deployments across AWS, Azure, and GCP."
        )
        extractor = EntityExtractor()
        entities = extractor.extract(text)

        assert "Autonomous Operations Agent" in entities.products
        assert "Agentic DevOps Platform" in entities.products
        assert "Salesforce" in entities.products
        assert "Tavily" in entities.products
        assert "Terraform" in entities.products
        assert "AWS" in entities.infrastructure
        assert "Azure" in entities.infrastructure
        assert "GCP" in entities.infrastructure

    def test_custom_keywords_injection(self) -> None:
        """Verify custom domain keywords can be supplied at initialization."""
        extractor = EntityExtractor(
            custom_keywords={
                "products": ["CustomCRMConnector", "SpecialTelemetry"],
                "compliance": ["HIPAA-Compliant"],
            }
        )
        text = "We use CustomCRMConnector with SpecialTelemetry under HIPAA-Compliant rules."
        entities = extractor.extract(text)

        assert "CustomCRMConnector" in entities.products
        assert "SpecialTelemetry" in entities.products
        assert "HIPAA-Compliant" in entities.compliance


class TestKnowledgeIndexerPipeline:
    """Integration tests verifying end-to-end ingest, chunking, embedding, and dual persistence."""

    @pytest.mark.asyncio
    async def test_index_document_lifecycle(
        self,
        sqlite_session: AsyncSession,
        fake_embeddings: FakeEmbeddings,
    ) -> None:
        """Verify full document parsing, chunking, embedding, DB insert, and vector store population."""
        vector_store = InMemoryVectorStore(embedding_model=fake_embeddings)
        indexer = KnowledgeIndexer(
            vector_store=vector_store,
            embedding_model=fake_embeddings,
        )

        soc2_path = SAMPLE_DATA_DIR / "compliance" / "soc2_summary.md"
        assert soc2_path.exists(), f"Sample file not found at {soc2_path}"

        # Index document
        result = await indexer.index_file(soc2_path, session=sqlite_session)

        # 1. Verify IndexingResult
        assert result.document is not None
        assert result.document.title == "SOC-2 Compliance Summary"
        assert result.total_chunks == 3  # Scope, Controls, Okta SCIM
        assert len(result.chunks) == 3
        assert len(result.vector_ids) == 3

        # 2. Verify relational DB persistence (KnowledgeDocument)
        doc_repo = KnowledgeDocumentRepository(sqlite_session)
        doc = await doc_repo.get(result.document.id)
        assert doc is not None
        assert doc.title == "SOC-2 Compliance Summary"
        assert doc.file_type == "md"
        assert doc.total_chunks == 3
        assert len(doc.file_hash) == 64

        # 3. Verify relational DB persistence (KnowledgeChunk)
        chunk_repo = KnowledgeChunkRepository(sqlite_session)
        chunks = await chunk_repo.list_by_document(doc.id)
        assert len(chunks) == 3

        # Verify chunk 0: Scope
        c0 = chunks[0]
        assert c0.section_name == "scope"
        assert c0.chunk_index == 0
        assert c0.embedding is not None
        assert len(c0.embedding) == 1536
        assert c0.metadata_json["citation"] == "[compliance:soc2_summary:scope]"
        assert "SOC-2 Type II" in c0.metadata_json["entities"]["compliance"]

        # Verify chunk 1: Controls
        c1 = chunks[1]
        assert c1.section_name == "controls"
        assert c1.metadata_json["citation"] == "[compliance:soc2_summary:controls]"
        assert "MFA" in c1.metadata_json["entities"]["compliance"]
        assert "AES-256" in c1.metadata_json["entities"]["compliance"]
        assert "TLS 1.3" in c1.metadata_json["entities"]["compliance"]

        # Verify chunk 2: Okta SCIM
        c2 = chunks[2]
        assert c2.section_name == "okta_scim"
        assert c2.metadata_json["citation"] == "[compliance:soc2_summary:okta_scim]"
        assert "Okta SCIM" in c2.metadata_json["entities"]["products"]

        # 4. Verify vector store state and search
        assert vector_store.count() == 3
        search_res = vector_store.similarity_search(c0.content, k=1)
        assert len(search_res) == 1
        assert (
            search_res[0]["metadata"]["citation"] == "[compliance:soc2_summary:scope]"
        )

        # 5. Verify query by section
        scope_chunks = await chunk_repo.list_by_section("scope")
        assert len(scope_chunks) >= 1
        assert scope_chunks[0].section_name == "scope"

    @pytest.mark.asyncio
    async def test_index_multiple_documents(
        self,
        sqlite_session: AsyncSession,
        fake_embeddings: FakeEmbeddings,
    ) -> None:
        """Verify indexing rate card and product catalog together."""
        vector_store = InMemoryVectorStore(embedding_model=fake_embeddings)
        indexer = KnowledgeIndexer(
            vector_store=vector_store,
            embedding_model=fake_embeddings,
        )

        rate_card_path = SAMPLE_DATA_DIR / "pricing" / "enterprise_rate_card.md"
        catalog_path = SAMPLE_DATA_DIR / "products" / "product_catalog.md"

        res_rate = await indexer.index_file(rate_card_path, session=sqlite_session)
        res_cat = await indexer.index_file(catalog_path, session=sqlite_session)

        # Rate card chunks: tier_1_starter (1), tier_2_midmarket (1), tier_3 (2 due to chunk_size) -> 4 chunks
        assert res_rate.total_chunks == 4
        # Product catalog chunks: autonomous_ops (2), devops_platform (1) -> 3 chunks
        assert res_cat.total_chunks == 3
        assert vector_store.count() == 7

        # Check citation tokens
        rate_citations = [c.metadata_json["citation"] for c in res_rate.chunks]
        assert "[pricing:enterprise_rate_card:tier_1_starter]" in rate_citations
        assert "[pricing:enterprise_rate_card:tier_2_midmarket]" in rate_citations
        assert "[pricing:enterprise_rate_card:tier_3]" in rate_citations

        cat_citations = [c.metadata_json["citation"] for c in res_cat.chunks]
        assert "[products:product_catalog:autonomous_operations_agent]" in cat_citations
        assert "[products:product_catalog:agentic_devops_platform]" in cat_citations

    @pytest.mark.asyncio
    async def test_index_document_deduplication(
        self,
        sqlite_session: AsyncSession,
        fake_embeddings: FakeEmbeddings,
    ) -> None:
        """Verify indexing identical document without reindex=True returns existing record."""
        vector_store = InMemoryVectorStore(embedding_model=fake_embeddings)
        indexer = KnowledgeIndexer(
            vector_store=vector_store,
            embedding_model=fake_embeddings,
        )

        soc2_path = SAMPLE_DATA_DIR / "compliance" / "soc2_summary.md"

        # First index
        res1 = await indexer.index_file(soc2_path, session=sqlite_session)
        assert vector_store.count() == 3

        # Second index without reindex
        res2 = await indexer.index_file(
            soc2_path, session=sqlite_session, reindex=False
        )
        assert res2.document is not None
        assert res1.document is not None
        assert res2.document.id == res1.document.id
        assert len(res2.chunks) == 3
        # Vector store count should remain 3 (no duplicate vectors)
        assert vector_store.count() == 3

    @pytest.mark.asyncio
    async def test_index_standalone_chunks(
        self,
        sqlite_session: AsyncSession,
        fake_embeddings: FakeEmbeddings,
    ) -> None:
        """Verify standalone DocumentChunk items can be indexed without a parent document."""
        vector_store = InMemoryVectorStore(embedding_model=fake_embeddings)
        indexer = KnowledgeIndexer(
            vector_store=vector_store,
            embedding_model=fake_embeddings,
        )

        standalone_chunks = [
            DocumentChunk(
                content="Enterprise tier requires deal size > $25,000 for SOC-2 Type II audit review.",
                doc_id="policy_rules",
                section="hitl_rules",
                chunk_index=0,
                citation="[policy:hitl_rules]",
            ),
            DocumentChunk(
                content="Autonomous Operations Agent syncs leads directly with Salesforce CRM.",
                doc_id="integrations",
                section="salesforce_sync",
                chunk_index=1,
                citation="[integrations:salesforce_sync]",
            ),
        ]

        db_chunks = await indexer.index_chunks(
            standalone_chunks,
            session=sqlite_session,
            document_title="Ad-Hoc Policy Rules",
        )

        assert len(db_chunks) == 2
        assert db_chunks[0].section_name == "hitl_rules"
        assert db_chunks[0].document_title == "Ad-Hoc Policy Rules"
        assert db_chunks[0].embedding is not None
        assert len(db_chunks[0].embedding) == 1536
        assert "$25,000" in db_chunks[0].metadata_json["entities"]["monetary"]
        assert "SOC-2 Type II" in db_chunks[0].metadata_json["entities"]["compliance"]

        assert vector_store.count() == 2
