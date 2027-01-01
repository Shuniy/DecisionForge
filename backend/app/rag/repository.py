from uuid import UUID, uuid4

import psycopg

from pgvector import Vector
from pgvector.psycopg import register_vector

from app.rag.document import DocumentChunk
from app.rag.embeddings import EmbeddingVector
from app.rag.retrieval import (
    RetrievedChunk,
    validate_top_k
)

from app.schemas.document import DocumentSummary

from app.rag.embeddings import EmbeddedChunk


class PostgresDocumentRepository:

    def __init__(self, database_url: str):
        self.database_url = database_url

    def save_document(
        self,
        chunks: list[EmbeddedChunk]
    ) -> UUID:

        if not chunks:
            raise ValueError("No chunks to save.")

        filename = chunks[0].chunk.filename
        model_id = chunks[0].embedding.model_id

        if any(
            item.chunk.filename != filename
            or item.embedding.model_id != model_id
            for item in chunks
        ):
            raise ValueError(
                "Chunks must belong to one document and model."
            )

        document_id = uuid4()

        rows = [
            (
                document_id,
                item.chunk.chunk_index,
                item.chunk.page_number,
                item.chunk.text,
                item.embedding.model_id,
                Vector(item.embedding.values)
            )
            for item in chunks
        ]

        with psycopg.connect(
            self.database_url,
            connect_timeout=5
        ) as conn:

            register_vector(conn)

            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO documents (id, filename)
                    VALUES (%s, %s)
                    """,
                    (document_id, filename)
                )

                cursor.executemany(
                    """
                    INSERT INTO document_chunks (
                        document_id,
                        chunk_index,
                        page_number,
                        content,
                        embedding_model,
                        embedding
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    rows
                )

        return document_id

    @staticmethod
    def _map_search_results(rows) -> list[RetrievedChunk]:
        return [
            RetrievedChunk(
                document_id=row[0],
                chunk=DocumentChunk(
                    filename=row[1],
                    page_number=row[2],
                    chunk_index=row[3],
                    text=row[4]
                ),
                similarity=1.0 - float(row[5])
            )
            for row in rows
        ]

    def search(
        self,
        embedding: EmbeddingVector,
        top_k: int = 5
    ) -> list[RetrievedChunk]:

        validate_top_k(top_k)

        with psycopg.connect(
            self.database_url,
            connect_timeout=5
        ) as conn:

            register_vector(conn)

            rows = conn.execute(
                """
                SELECT
                    d.id,
                    d.filename,
                    c.page_number,
                    c.chunk_index,
                    c.content,
                    c.embedding <=> %s AS distance
                FROM document_chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE c.embedding_model = %s
                ORDER BY distance
                LIMIT %s
                """,
                (
                    Vector(embedding.values),
                    embedding.model_id,
                    top_k
                )
            ).fetchall()

        return self._map_search_results(rows)

    def search_keywords(
        self,
        query: str,
        embedding: EmbeddingVector,
        top_k: int = 10
    ) -> list[RetrievedChunk]:

        validate_top_k(top_k)

        with psycopg.connect(
            self.database_url,
            connect_timeout=5
        ) as conn:

            register_vector(conn)

            rows = conn.execute(
                """
                WITH q AS (
                    SELECT websearch_to_tsquery(
                        'english', %s
                    ) AS terms
                )
                SELECT
                    d.id,
                    d.filename,
                    c.page_number,
                    c.chunk_index,
                    c.content,
                    c.embedding <=> %s AS distance
                FROM document_chunks c
                JOIN documents d ON d.id = c.document_id
                CROSS JOIN q
                WHERE c.embedding_model = %s
                AND to_tsvector('english', c.content) @@ q.terms
                ORDER BY ts_rank_cd(
                    to_tsvector('english', c.content),
                    q.terms
                ) DESC, distance ASC
                LIMIT %s
                """,
                (
                    query,
                    Vector(embedding.values),
                    embedding.model_id,
                    top_k
                )
            ).fetchall()

        return self._map_search_results(rows)

    def list_documents(self) -> list[DocumentSummary]:

        with psycopg.connect(
            self.database_url,
            connect_timeout=5
        ) as conn:

            rows = conn.execute(
                """
                SELECT
                    d.id,
                    d.filename,
                    COUNT(c.chunk_index),
                    MIN(c.embedding_model),
                    d.created_at
                FROM documents d
                JOIN document_chunks c
                    ON d.id = c.document_id
                GROUP BY d.id, d.filename, d.created_at
                ORDER BY d.created_at DESC, d.id
                LIMIT 100
                """
            ).fetchall()

        return [
            DocumentSummary(
                document_id=row[0],
                filename=row[1],
                chunk_count=row[2],
                embedding_model=row[3],
                created_at=row[4]
            )
            for row in rows
        ]