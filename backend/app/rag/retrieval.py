from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.rag.document import DocumentChunk
from app.rag.embeddings import (
    EmbeddingProvider,
    EmbeddingVector,
    embed_query
)


@dataclass(frozen=True)
class RetrievedChunk:
    document_id: UUID
    chunk: DocumentChunk
    similarity: float


class ChunkSearchRepository(Protocol):

    def search(
        self,
        embedding: EmbeddingVector,
        top_k: int = 5
    ) -> list[RetrievedChunk]:
        ...


def validate_top_k(top_k: int):
    if not 1 <= top_k <= 50:
        raise ValueError("top_k must be between 1 and 50.")


def retrieve(
    query: str,
    provider: EmbeddingProvider,
    repository: ChunkSearchRepository,
    top_k: int = 5
) -> list[RetrievedChunk]:

    validate_top_k(top_k)

    embedding = embed_query(query, provider)

    return repository.search(embedding, top_k)