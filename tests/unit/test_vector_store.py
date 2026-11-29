"""Unit tests for VectorStoreService protocol, InMemory and Qdrant adapters (Phase 5 Task P5-1)."""

import uuid
from typing import Any

import pytest

from backend.app.core.llm import FakeEmbeddings
from rag.vector_store import (
    InMemoryVectorStore,
    QdrantVectorStore,
    VectorStoreService,
    get_vector_store,
)


def test_vector_store_service_protocol_conformance():
    """Verify both InMemory and Qdrant adapters conform to VectorStoreService protocol."""
    embeddings = FakeEmbeddings()
    in_memory = InMemoryVectorStore(embedding_model=embeddings)
    assert isinstance(in_memory, VectorStoreService)

    qdrant_store = QdrantVectorStore(
        embedding_model=embeddings,
        location=":memory:",
        collection_name="test_conformance",
    )
    assert isinstance(qdrant_store, VectorStoreService)


def test_in_memory_vector_store_lifecycle():
    """Test full add, search, score threshold, delete, and clear lifecycle on InMemoryVectorStore."""
    embeddings = FakeEmbeddings()
    store = InMemoryVectorStore(embedding_model=embeddings)
    assert store.count() == 0

    texts = [
        "TechOps Corp delivers SOC-2 Type II certified autonomous digital employees.",
        "Pricing tiers start at $12,000 for Mid-Market and $48,000 for Enterprise.",
        "Okta SCIM 2.0 integration allows automated user provisioning and RBAC sync.",
    ]
    metadatas: list[dict[str, Any]] = [
        {"doc_id": "compliance", "section": "soc2_summary"},
        {"doc_id": "pricing", "section": "enterprise_rate_card"},
        {"doc_id": "security", "section": "okta_scim"},
    ]
    doc_ids = ["doc_comp_1", "doc_price_1", "doc_sec_1"]

    # 1. Add texts
    returned_ids = store.add_texts(texts=texts, metadatas=metadatas, ids=doc_ids)
    assert returned_ids == doc_ids
    assert store.count() == 3

    # 2. Similarity search with score (exact match produces score 1.0)
    exact_text = texts[0]
    results = store.similarity_search_with_score(exact_text, k=2)
    assert len(results) == 2
    top_doc, score = results[0]
    assert "text" in top_doc
    assert top_doc["id"] == "doc_comp_1"
    assert top_doc["metadata"]["doc_id"] == "compliance"
    assert score == 1.0

    # 3. Simple similarity search (documents only)
    docs = store.similarity_search(texts[2], k=1)
    assert len(docs) == 1
    assert docs[0]["id"] == "doc_sec_1"

    # 4. Score threshold filtering (only exact match passes threshold 0.99)
    high_threshold_results = store.similarity_search_with_score(
        exact_text, k=5, score_threshold=0.99
    )
    assert len(high_threshold_results) == 1
    assert high_threshold_results[0][0]["id"] == "doc_comp_1"

    # 5. Delete specific document
    deleted = store.delete(["doc_price_1"])
    assert deleted is True
    assert store.count() == 2
    remaining_ids = [d["id"] for d in store.similarity_search("pricing", k=5)]
    assert "doc_price_1" not in remaining_ids

    # 6. Clear all
    store.clear()
    assert store.count() == 0


def test_qdrant_vector_store_lifecycle():
    """Test full add, search, score threshold, delete, and clear lifecycle on QdrantVectorStore."""
    embeddings = FakeEmbeddings()
    store = QdrantVectorStore(
        embedding_model=embeddings,
        location=":memory:",
        collection_name="techops_test_collection",
        vector_size=1536,
    )
    assert store.count() == 0

    texts = [
        "TechOps Corp platform automates inbound operational workflows with human oversight.",
        "Deterministic HITL threshold gates deals above $25,000 for mandatory approval.",
    ]
    metadatas: list[dict[str, Any]] = [
        {"doc_id": "overview", "section": "platform_intro"},
        {"doc_id": "governance", "section": "hitl_policy"},
    ]
    doc_ids = [str(uuid.uuid4()), str(uuid.uuid4())]

    # 1. Add texts
    returned_ids = store.add_texts(texts=texts, metadatas=metadatas, ids=doc_ids)
    assert returned_ids == doc_ids
    assert store.count() == 2

    # 2. Similarity search with score
    results = store.similarity_search_with_score("human in the loop approval gate", k=1)
    assert len(results) == 1
    top_doc, score = results[0]
    assert top_doc["metadata"]["section"] == "hitl_policy"
    assert 0.0 <= score <= 1.0

    # 3. Delete specific document
    deleted = store.delete([doc_ids[0]])
    assert deleted is True
    assert store.count() == 1

    # 4. Clear collection
    store.clear()
    assert store.count() == 0


def test_vector_store_factory_memory(monkeypatch: pytest.MonkeyPatch):
    """Test get_vector_store returns InMemoryVectorStore when configured."""
    monkeypatch.setenv("VECTOR_STORE", "memory")
    store = get_vector_store()
    assert isinstance(store, InMemoryVectorStore)
    assert isinstance(store, VectorStoreService)


def test_vector_store_factory_qdrant(monkeypatch: pytest.MonkeyPatch):
    """Test get_vector_store returns QdrantVectorStore when configured."""
    monkeypatch.setenv("VECTOR_STORE", "qdrant")
    store = get_vector_store(location=":memory:")
    assert isinstance(store, QdrantVectorStore)
    assert isinstance(store, VectorStoreService)


def test_vector_store_factory_unsupported():
    """Test get_vector_store raises ValueError for invalid store type."""
    with pytest.raises(ValueError, match="Unsupported vector store type"):
        get_vector_store(store_type="milvus")  # type: ignore[arg-type]


def test_replaceable_integration_n3_invariant():
    """Verify consumer code operates polymorphically through VectorStoreService protocol (N3)."""
    embeddings = FakeEmbeddings()
    stores: list[VectorStoreService] = [
        InMemoryVectorStore(embedding_model=embeddings),
        QdrantVectorStore(
            embedding_model=embeddings,
            location=":memory:",
            collection_name=f"test_n3_{uuid.uuid4().hex[:8]}",
        ),
    ]

    for store in stores:
        doc_id = str(uuid.uuid4())
        ids = store.add_texts(
            texts=["Knowledge grounding chunk for enterprise inquiry."],
            metadatas=[{"citation": "doc:sec"}],
            ids=[doc_id],
        )
        assert ids == [doc_id]
        assert store.count() == 1

        matches = store.similarity_search("enterprise inquiry", k=1)
        assert len(matches) == 1
        assert matches[0]["metadata"]["citation"] == "doc:sec"

        store.clear()
        assert store.count() == 0
