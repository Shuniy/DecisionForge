import json

import httpx
import psycopg

from ollama import ResponseError

from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import (
    ChunkSearchRepository,
    retrieve
)
from app.schemas.recommendation import RecommendationRequest


class RAGError(Exception):
    pass


class RAGService:

    def __init__(
        self,
        provider: EmbeddingProvider,
        repository: ChunkSearchRepository
    ):
        self.provider = provider
        self.repository = repository

    def build_prompt(
        self,
        request: RecommendationRequest
    ) -> str:

        try:
            results = retrieve(
                request.requirements,
                self.provider,
                self.repository,
                top_k=3
            )

        except (
            psycopg.Error,
            ResponseError,
            httpx.RequestError,
            ConnectionError,
            ValueError
        ) as exc:
            raise RAGError(
                "Knowledge retrieval is temporarily unavailable."
            ) from exc

        evidence = [
            {
                "source_id": f"S{index}",
                "filename": result.chunk.filename,
                "page_number": result.chunk.page_number,
                "text": result.chunk.text[:800]
            }
            for index, result in enumerate(results, start=1)
        ]

        return json.dumps(
            {
                "request": request.model_dump(),
                "retrieved_evidence": evidence
            },
            ensure_ascii=False
        )