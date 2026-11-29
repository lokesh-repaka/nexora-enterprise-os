"""Vector store service protocol and adapters (Phase 5 Task P5-1).

Provides a replaceable vector storage interface (N3) with InMemory and Qdrant
implementations. The calling application remains agnostic of the underlying store.
"""

import math
import uuid
from typing import Any, Literal, Protocol, runtime_checkable

from langchain_core.embeddings import Embeddings
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointIdsList, PointStruct, VectorParams

from backend.app.core.config import get_settings
from backend.app.core.llm import get_embedding_model
from backend.app.core.logging import get_logger

logger = get_logger(__name__)


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two numeric vectors."""
    dot_product = sum(a * b for a, b in zip(vec_a, vec_b, strict=False))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot_product / (norm_a * norm_b)


def _to_valid_uuid_str(val: str) -> str:
    """Ensure a string ID is a valid RFC 4122 UUID for Qdrant storage."""
    try:
        return str(uuid.UUID(val))
    except ValueError:
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, val))


@runtime_checkable
class VectorStoreService(Protocol):
    """Protocol defining the standard contract for vector storage and retrieval (N3)."""

    def add_texts(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]] | None = None,
        ids: list[str] | None = None,
    ) -> list[str]:
        """Embed and index texts with associated metadata into the vector store."""
        ...

    def similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        score_threshold: float | None = None,
    ) -> list[tuple[dict[str, Any], float]]:
        """Perform dense vector search returning matched document dicts and similarity scores."""
        ...

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        score_threshold: float | None = None,
    ) -> list[dict[str, Any]]:
        """Perform dense vector search returning matched document dicts only."""
        ...

    def count(self) -> int:
        """Return total number of vector items in the collection."""
        ...

    def clear(self) -> None:
        """Clear all stored vectors from the collection."""
        ...

    def delete(self, ids: list[str]) -> bool:
        """Delete specific vectors by their document IDs."""
        ...


class InMemoryVectorStore:
    """Pure in-memory vector store implementation for 100% offline testing (N1, N3)."""

    def __init__(self, embedding_model: Embeddings | None = None) -> None:
        """Initialize in-memory vector store with an embedding provider."""
        self.embedding_model = embedding_model or get_embedding_model()
        self.documents: list[dict[str, Any]] = []

    def add_texts(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]] | None = None,
        ids: list[str] | None = None,
    ) -> list[str]:
        """Embed and store texts in memory."""
        assigned_ids = ids if ids is not None else [str(uuid.uuid4()) for _ in texts]
        embeddings = self.embedding_model.embed_documents(texts)

        for i, text in enumerate(texts):
            doc_id = assigned_ids[i]
            meta = metadatas[i] if metadatas and i < len(metadatas) else {}
            emb = embeddings[i]
            self.documents.append(
                {
                    "id": doc_id,
                    "text": text,
                    "metadata": meta,
                    "embedding": emb,
                }
            )

        return assigned_ids

    def similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        score_threshold: float | None = None,
    ) -> list[tuple[dict[str, Any], float]]:
        """Compute cosine similarity against all stored vectors and return top k."""
        if not self.documents:
            return []

        query_vec = self.embedding_model.embed_query(query)
        scored: list[tuple[dict[str, Any], float]] = []

        for doc in self.documents:
            score = _cosine_similarity(query_vec, doc["embedding"])
            if score_threshold is not None and score < score_threshold:
                continue
            item = {
                "id": doc["id"],
                "text": doc["text"],
                "metadata": doc["metadata"],
            }
            scored.append((item, round(score, 4)))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:k]

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        score_threshold: float | None = None,
    ) -> list[dict[str, Any]]:
        """Return top matching documents without scores."""
        scored = self.similarity_search_with_score(
            query, k=k, score_threshold=score_threshold
        )
        return [doc for doc, _ in scored]

    def count(self) -> int:
        """Return count of vectors stored in memory."""
        return len(self.documents)

    def clear(self) -> None:
        """Wipe all documents from in-memory collection."""
        self.documents.clear()

    def delete(self, ids: list[str]) -> bool:
        """Remove documents matching the given IDs."""
        id_set = set(ids)
        initial_len = len(self.documents)
        self.documents = [doc for doc in self.documents if doc["id"] not in id_set]
        return len(self.documents) < initial_len


class QdrantVectorStore:
    """Production Qdrant vector store adapter supporting dense search and filtering."""

    def __init__(
        self,
        embedding_model: Embeddings | None = None,
        location: str | None = None,
        url: str | None = None,
        api_key: str | None = None,
        collection_name: str | None = None,
        vector_size: int = 1536,
    ) -> None:
        """Initialize Qdrant client and ensure collection exists."""
        settings = get_settings()
        self.embedding_model = embedding_model or get_embedding_model()
        self.collection_name = collection_name or settings.QDRANT_COLLECTION
        self.vector_size = vector_size

        if location is not None:
            self.client = QdrantClient(location=location)
        elif url is not None:
            self.client = QdrantClient(url=url, api_key=api_key)
        else:
            self.client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY,
            )

        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """Create the collection if it does not already exist."""
        collections = self.client.get_collections().collections
        exists = any(c.name == self.collection_name for c in collections)
        if not exists:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE,
                ),
            )

    def add_texts(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]] | None = None,
        ids: list[str] | None = None,
    ) -> list[str]:
        """Generate embeddings and upsert points to Qdrant."""
        assigned_ids = ids if ids is not None else [str(uuid.uuid4()) for _ in texts]
        embeddings = self.embedding_model.embed_documents(texts)
        points: list[PointStruct] = []

        for i, text in enumerate(texts):
            original_id = assigned_ids[i]
            point_id = _to_valid_uuid_str(original_id)
            meta = metadatas[i] if metadatas and i < len(metadatas) else {}
            payload: dict[str, Any] = {
                "text": text,
                "_original_id": original_id,
                **meta,
            }
            points.append(
                PointStruct(
                    id=point_id,
                    vector=embeddings[i],
                    payload=payload,
                )
            )

        self.client.upsert(collection_name=self.collection_name, points=points)
        return assigned_ids

    def similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        score_threshold: float | None = None,
    ) -> list[tuple[dict[str, Any], float]]:
        """Query Qdrant points by dense vector embedding."""
        query_vec = self.embedding_model.embed_query(query)
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vec,
            limit=k,
            score_threshold=score_threshold,
        )

        results: list[tuple[dict[str, Any], float]] = []
        for point in response.points:
            payload = dict(point.payload or {})
            original_id = payload.pop("_original_id", str(point.id))
            text = payload.pop("text", "")
            item = {
                "id": original_id,
                "text": text,
                "metadata": payload,
            }
            score = round(float(point.score), 4)
            results.append((item, score))

        return results

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        score_threshold: float | None = None,
    ) -> list[dict[str, Any]]:
        """Return top matching documents from Qdrant without scores."""
        scored = self.similarity_search_with_score(
            query, k=k, score_threshold=score_threshold
        )
        return [doc for doc, _ in scored]

    def count(self) -> int:
        """Return total count of points in Qdrant collection."""
        result = self.client.count(collection_name=self.collection_name)
        return result.count

    def clear(self) -> None:
        """Recreate collection in Qdrant, dropping all vectors."""
        self.client.delete_collection(collection_name=self.collection_name)
        self._ensure_collection()

    def delete(self, ids: list[str]) -> bool:
        """Delete points from Qdrant by original IDs."""
        qdrant_ids: list[int | str | uuid.UUID] = [
            _to_valid_uuid_str(doc_id) for doc_id in ids
        ]
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=PointIdsList(points=qdrant_ids),
        )
        return True


def get_vector_store(
    store_type: Literal["memory", "qdrant"] | None = None,
    embedding_model: Embeddings | None = None,
    **kwargs: Any,
) -> VectorStoreService:
    """Factory creating configured VectorStoreService instance (N3).

    Args:
        store_type: Explicit vector store type or None to read from settings.
        embedding_model: Embeddings instance or None for default configured model.
        **kwargs: Store-specific configuration overrides (e.g., location, url).

    Returns:
        VectorStoreService adapter implementing the unified interface.
    """
    settings = get_settings()
    resolved_type = store_type or settings.VECTOR_STORE

    if resolved_type == "memory":
        return InMemoryVectorStore(embedding_model=embedding_model)
    elif resolved_type == "qdrant":
        return QdrantVectorStore(embedding_model=embedding_model, **kwargs)
    else:
        raise ValueError(
            f"Unsupported vector store type: '{resolved_type}'. Must be 'memory' or 'qdrant'."
        )
