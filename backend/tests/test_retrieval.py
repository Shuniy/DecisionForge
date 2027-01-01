import pytest

from unittest.mock import Mock

from app.rag.retrieval import retrieve
from app.rag.embeddings import DIMENSIONS


def test_retrieve():
    provider = Mock()
    provider.model_id = "mock:test"

    provider.embed.return_value = [
        [1.0] + [0.0] * (DIMENSIONS - 1)
    ]

    repository = Mock()
    repository.search.return_value = []

    results = retrieve(
        "Which database should I use?",
        provider,
        repository,
        top_k=3
    )

    assert results == []

    embedding, top_k = repository.search.call_args.args

    assert embedding.model_id == "mock:test"
    assert len(embedding.values) == DIMENSIONS
    assert top_k == 3

    provider.embed.assert_called_once_with(
        ["Which database should I use?"],
        is_query=True
    )


@pytest.mark.parametrize("top_k", [0, -1, 51])
def test_invalid_top_k(top_k):
    provider = Mock()
    repository = Mock()

    with pytest.raises(ValueError):
        retrieve(
            "Database",
            provider,
            repository,
            top_k=top_k
        )

    provider.embed.assert_not_called()
    repository.search.assert_not_called()

from uuid import uuid4

from app.rag.document import DocumentChunk
from app.rag.retrieval import (
    RetrievedChunk,
    fuse_rankings,
    retrieve_hybrid
)


def make_result(text, similarity):
    return RetrievedChunk(
        document_id=uuid4(),
        chunk=DocumentChunk(
            "test.md", None, 0, text
        ),
        similarity=similarity
    )


def test_rank_fusion():
    a = make_result("A", 0.9)
    b = make_result("B", 0.8)
    c = make_result("C", 0.6)

    results = fuse_rankings(
        [[a, b], [c, b]],
        top_k=3
    )

    assert results[0] == b
    assert len(results) == 3


def test_rank_fusion_threshold():
    relevant = make_result("Relevant", 0.8)
    irrelevant = make_result("Irrelevant", 0.2)

    results = fuse_rankings(
        [[relevant], [irrelevant, relevant]],
        min_similarity=0.45
    )

    assert results == [relevant]


def test_hybrid_retrieval():
    provider = Mock()
    provider.model_id = "mock:test"
    provider.embed.return_value = [
        [1.0] + [0.0] * 767
    ]

    repository = Mock()
    result = make_result("Relevant", 0.85)

    repository.search.return_value = [result]
    repository.search_keywords.return_value = [result]

    results = retrieve_hybrid(
        "PostgreSQL",
        provider,
        repository
    )

    assert results == [result]

    provider.embed.assert_called_once()
    repository.search.assert_called_once()
    repository.search_keywords.assert_called_once()