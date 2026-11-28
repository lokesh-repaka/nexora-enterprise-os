"""In-memory vector store adapter for 100% offline testing (N1, N3)."""

import math
import uuid
from typing import Any

from langchain_core.embeddings import Embeddings

from backend.app.core.llm import FakeEmbeddings


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two numeric vectors."""
    dot_product = sum(a * b for a, b in zip(vec_a, vec_b, strict=False))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot_product / (norm_a * norm_b)


class InMemoryVectorStore:
    """Pure in-memory vector store supporting dense similarity search offline."""

    def __init__(self, embedding_model: Embeddings | None = None):
        self.embedding_model = embedding_model or FakeEmbeddings()
        self.documents: list[dict[str, Any]] = []

    def add_texts(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]] | None = None,
        ids: list[str] | None = None,
    ) -> list[str]:
        """Generate embeddings and store text documents in memory."""
        assigned_ids = ids or [str(uuid.uuid4()) for _ in texts]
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
        self, query: str, k: int = 4
    ) -> list[tuple[dict[str, Any], float]]:
        """Perform nearest-neighbor search returning documents and cosine similarity scores."""
        if not self.documents:
            return []

        query_vec = self.embedding_model.embed_query(query)
        scored: list[tuple[dict[str, Any], float]] = []

        for doc in self.documents:
            score = _cosine_similarity(query_vec, doc["embedding"])
            scored.append((doc, round(score, 4)))

        # Sort descending by score
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:k]

    def similarity_search(self, query: str, k: int = 4) -> list[dict[str, Any]]:
        """Perform nearest-neighbor search returning top k matching documents."""
        scored = self.similarity_search_with_score(query, k=k)
        return [doc for doc, _ in scored]

    def count(self) -> int:
        """Return total count of indexed vectors."""
        return len(self.documents)

    def clear(self) -> None:
        """Clear all stored vectors."""
        self.documents.clear()
