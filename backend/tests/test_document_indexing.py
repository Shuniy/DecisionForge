from unittest.mock import Mock
from uuid import uuid4

from app.rag.indexing import DocumentIndexingService


def test_document_indexing():
    provider = Mock()
    provider.model_id = "mock:test"

    provider.embed.return_value = [
        [1.0] + [0.0] * 767
    ]

    repository = Mock()
    document_id = uuid4()
    repository.save_document.return_value = document_id

    service = DocumentIndexingService(
        provider,
        repository
    )

    response = service.index_document(
        "architecture.md",
        b"PostgreSQL supports relational data."
    )

    assert response.document_id == document_id
    assert response.filename == "architecture.md"
    assert response.chunk_count == 1
    assert response.embedding_model == "mock:test"

    provider.embed.assert_called_once()
    repository.save_document.assert_called_once()