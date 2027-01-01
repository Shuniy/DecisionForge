import os

import psycopg
import pytest

from app.rag.document import DocumentChunk
from app.rag.embeddings import (
    EmbeddedChunk,
    EmbeddingVector
)
from app.rag.repository import PostgresDocumentRepository


def test_empty_document():
    repository = PostgresDocumentRepository("unused")

    with pytest.raises(ValueError):
        repository.save_document([])


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="Test database is not configured"
)
def test_save_document():

    database_url = os.environ["TEST_DATABASE_URL"]

    repository = PostgresDocumentRepository(database_url)

    chunk = EmbeddedChunk(
        chunk=DocumentChunk(
            "test.pdf", 1, 0, "PostgreSQL supports vectors."
        ),
        embedding=EmbeddingVector(
            "mock:test",
            [1.0] + [0.0] * 767
        )
    )

    document_id = repository.save_document([chunk])

    try:
        with psycopg.connect(database_url) as conn:
            row = conn.execute(
                """
                SELECT content, vector_dims(embedding)
                FROM document_chunks
                WHERE document_id = %s
                """,
                (document_id,)
            ).fetchone()

        assert row == (
            "PostgreSQL supports vectors.",
            768
        )

    finally:
        with psycopg.connect(database_url) as conn:
            conn.execute(
                "DELETE FROM documents WHERE id = %s",
                (document_id,)
            )