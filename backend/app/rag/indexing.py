from typing import Protocol
from uuid import UUID

import httpx
import psycopg

from ollama import ResponseError

from app.rag.ingestion import ingest_document
from app.rag.chunking import chunk_document
from app.rag.embeddings import (
    EmbeddedChunk,
    EmbeddingProvider,
    embed_chunks
)
from app.schemas.document import DocumentIndexResponse


MAX_INDEX_CHUNKS = 128


class DocumentIndexingError(Exception):
    pass


class DocumentWriteRepository(Protocol):

    def save_document(
        self,
        chunks: list[EmbeddedChunk]
    ) -> UUID:
        ...


class DocumentIndexingService:

    def __init__(
        self,
        provider: EmbeddingProvider,
        repository: DocumentWriteRepository
    ):
        self.provider = provider
        self.repository = repository

    def index_document(
        self,
        filename: str,
        content: bytes
    ) -> DocumentIndexResponse:

        document = ingest_document(filename, content)

        chunks = chunk_document(
            document,
            chunk_size=800,
            overlap=100
        )

        if not chunks or len(chunks) > MAX_INDEX_CHUNKS:
            raise ValueError("Invalid document chunk count.")

        try:
            embedded_chunks = embed_chunks(
                chunks,
                self.provider
            )

            document_id = self.repository.save_document(
                embedded_chunks
            )

        except (
            psycopg.Error,
            ResponseError,
            httpx.RequestError,
            ConnectionError,
            ValueError
        ) as exc:
            raise DocumentIndexingError(
                "Document indexing failed."
            ) from exc

        return DocumentIndexResponse(
            document_id=document_id,
            filename=document.filename,
            chunk_count=len(chunks),
            embedding_model=self.provider.model_id
        )