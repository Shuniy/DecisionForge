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