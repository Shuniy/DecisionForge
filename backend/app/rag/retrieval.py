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

class HybridSearchRepository(
    ChunkSearchRepository,
    Protocol
):

    def search_keywords(
        self,
        query: str,
        embedding: EmbeddingVector,
        top_k: int = 10
    ) -> list[RetrievedChunk]:
        ...


def fuse_rankings(
    rankings: list[list[RetrievedChunk]],
    top_k: int = 5,
    min_similarity: float = -1.0
) -> list[RetrievedChunk]:

    validate_top_k(top_k)

    scores = {}
    candidates = {}

    for ranking in rankings:
        seen = set()

        for rank, result in enumerate(ranking, start=1):
            key = (
                result.document_id,
                result.chunk.chunk_index
            )

            if (
                key in seen
                or result.similarity < min_similarity
            ):
                continue

            seen.add(key)

            scores[key] = (
                scores.get(key, 0.0) + 1 / (60 + rank)
            )

            candidates[key] = result

    ordered = sorted(
        scores,
        key=lambda key: (
            -scores[key],
            -candidates[key].similarity
        )
    )

    return [
        candidates[key]
        for key in ordered[:top_k]
    ]


def retrieve_hybrid(
    query: str,
    provider: EmbeddingProvider,
    repository: HybridSearchRepository,
    top_k: int = 5,
    candidate_k: int = 10,
    min_similarity: float = -1.0
) -> list[RetrievedChunk]:

    validate_top_k(top_k)
    validate_top_k(candidate_k)

    if candidate_k < top_k:
        raise ValueError(
            "Candidate count must be at least top_k."
        )

    if not -1 <= min_similarity <= 1:
        raise ValueError("Invalid similarity threshold.")

    embedding = embed_query(query, provider)

    semantic = repository.search(
        embedding, candidate_k
    )

    keyword = repository.search_keywords(
        query, embedding, candidate_k
    )

    return fuse_rankings(
        [semantic, keyword],
        top_k,
        min_similarity
    )