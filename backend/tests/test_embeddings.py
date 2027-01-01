import pytest

from unittest.mock import Mock

from app.rag.document import DocumentChunk
from app.rag.embeddings import (
    DIMENSIONS,
    embed_chunks,
    embed_query
)


def make_provider():
    provider = Mock()
    provider.model_id = "mock:test"

    provider.embed.side_effect = (
        lambda texts, **kwargs: [
            [3.0, 4.0] + [0.0] * (DIMENSIONS - 2)
            for _ in texts
        ]
    )

    return provider


def test_embed_chunks():
    provider = make_provider()

    chunks = [
        DocumentChunk("sample.pdf", 1, 0, "PostgreSQL"),
        DocumentChunk("sample.pdf", 1, 1, "Redis")
    ]

    results = embed_chunks(chunks, provider)

    assert len(results) == 2
    assert results[0].chunk == chunks[0]
    assert results[0].embedding.model_id == "mock:test"
    assert len(results[0].embedding.values) == DIMENSIONS

    assert results[0].embedding.values[:2] == [0.6, 0.8]


def test_embed_query():
    provider = make_provider()

    result = embed_query(
        "Which database should I use?",
        provider
    )

    assert len(result.values) == DIMENSIONS

    provider.embed.assert_called_once_with(
        ["Which database should I use?"],
        is_query=True
    )


def test_invalid_dimensions():
    provider = Mock()
    provider.embed.return_value = [[1.0, 2.0]]

    with pytest.raises(ValueError):
        embed_query("Database", provider)


def test_empty_chunks():
    provider = make_provider()

    assert embed_chunks([], provider) == []

    provider.embed.assert_not_called()