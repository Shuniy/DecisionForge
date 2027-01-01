import json

import httpx
import psycopg

from app.rag.retrieval import (
    HybridSearchRepository,
    retrieve,
    retrieve_hybrid
)

from ollama import ResponseError

from dataclasses import dataclass
from app.schemas.recommendation import SourceCitation

from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import (
    ChunkSearchRepository,
    retrieve
)
from app.schemas.recommendation import RecommendationRequest


class RAGError(Exception):
    pass


class InvalidCitationError(ValueError):
    pass


@dataclass(frozen=True)
class RAGContext:
    prompt: str
    sources: dict[str, SourceCitation]

    def resolve_citations(
        self,
        citation_ids: list[str]
    ) -> list[SourceCitation]:

        if any(
            source_id not in self.sources
            for source_id in citation_ids
        ):
            raise InvalidCitationError(
                "Unknown citation ID."
            )

        return [
            self.sources[source_id]
            for source_id in dict.fromkeys(citation_ids)
        ]


class RAGService:

    def __init__(
        self,
        provider: EmbeddingProvider,
        repository: HybridSearchRepository,
        min_similarity: float = 0.45,
        strategy: str = "semantic"
    ):
        if not -1 <= min_similarity <= 1:
            raise ValueError("Invalid similarity threshold.")

        if strategy not in ("semantic", "hybrid"):
            raise ValueError("Invalid retrieval strategy.")

        self.provider = provider
        self.repository = repository
        self.min_similarity = min_similarity
        self.strategy = strategy

    def build_context(
        self,
        request: RecommendationRequest
    ) -> RAGContext:

        try:
            if self.strategy == "hybrid":
                results = retrieve_hybrid(
                    request.requirements,
                    self.provider,
                    self.repository,
                    top_k=3,
                    candidate_k=10,
                    min_similarity=self.min_similarity
                )
            else:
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

        relevant_results = [
            result for result in results
            if result.similarity >= self.min_similarity
        ]

        sources = {}

        for index, result in enumerate(relevant_results, start=1):
            source_id = f"S{index}"

            sources[source_id] = SourceCitation(
                source_id=source_id,
                document_id=result.document_id,
                filename=result.chunk.filename,
                page_number=result.chunk.page_number,
                chunk_index=result.chunk.chunk_index,
                excerpt=result.chunk.text[:800],
                similarity=result.similarity
            )

        evidence = [
            {
                "source_id": source.source_id,
                "filename": source.filename,
                "page_number": source.page_number,
                "text": source.excerpt
            }
            for source in sources.values()
        ]

        prompt = json.dumps(
            {
                "request": request.model_dump(
                    mode="json",
                    exclude={
                        "history": {
                            "__all__": {
                                "response": {"citations"}
                            }
                        }
                    }
                ),
                "retrieved_evidence": evidence
            },
            ensure_ascii=False
        )

        return RAGContext(prompt, sources)

    def build_prompt(
        self,
        request: RecommendationRequest
    ) -> str:
        return self.build_context(request).prompt

    