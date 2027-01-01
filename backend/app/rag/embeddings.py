from dataclasses import dataclass
from math import hypot, isfinite
from typing import Protocol

from app.rag.document import DocumentChunk


DIMENSIONS = 768


class EmbeddingProvider(Protocol):

    model_id: str

    def embed(
        self,
        texts: list[str],
        *,
        is_query: bool = False
    ) -> list[list[float]]:
        ...


@dataclass(frozen=True)
class EmbeddingVector:
    model_id: str
    values: list[float]


@dataclass(frozen=True)
class EmbeddedChunk:
    chunk: DocumentChunk
    embedding: EmbeddingVector


def embed_texts(
    provider: EmbeddingProvider,
    texts: list[str],
    *,
    is_query: bool = False
) -> list[EmbeddingVector]:

    if not texts:
        return []

    if any(not text.strip() for text in texts):
        raise ValueError("Embedding input cannot be empty.")

    vectors = provider.embed(
        texts,
        is_query=is_query
    )

    if len(vectors) != len(texts):
        raise ValueError("Incorrect embedding count.")

    results = []

    for vector in vectors:
        if len(vector) != DIMENSIONS:
            raise ValueError("Incorrect embedding dimension.")

        norm = hypot(*vector)

        if not isfinite(norm) or norm == 0:
            raise ValueError("Invalid embedding vector.")

        results.append(
            EmbeddingVector(
                model_id=provider.model_id,
                values=[value / norm for value in vector]
            )
        )

    return results


def embed_chunks(
    chunks: list[DocumentChunk],
    provider: EmbeddingProvider,
    batch_size: int = 16
) -> list[EmbeddedChunk]:

    if batch_size < 1:
        raise ValueError("Batch size must be positive.")

    results = []

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]

        vectors = embed_texts(
            provider,
            [chunk.text for chunk in batch]
        )

        results.extend(
            EmbeddedChunk(chunk, vector)
            for chunk, vector in zip(batch, vectors)
        )

    return results


def embed_query(
    query: str,
    provider: EmbeddingProvider
) -> EmbeddingVector:

    return embed_texts(
        provider,
        [query],
        is_query=True
    )[0]