import os

from fastapi import HTTPException

from app.access import get_gemini_limiter
from app.llm.ollama_provider import OllamaProvider
from app.llm.gemini_provider import GeminiProvider
from app.services.recommendation import RecommendationService

from app.rag.embedding_providers import get_embedding_provider
from app.rag.repository import PostgresDocumentRepository
from app.rag.service import RAGService
from app.access import document_uploads_enabled
from app.rag.indexing import DocumentIndexingService


def get_recommendation_service() -> RecommendationService:

    provider = os.getenv("LLM_PROVIDER", "mock")
    rag_service = get_rag_service(provider)

    if provider == "ollama":
        return RecommendationService(
            OllamaProvider(
                host=os.getenv(
                    "OLLAMA_HOST", "http://localhost:11434"
                ),
                model=os.getenv(
                    "OLLAMA_MODEL", "qwen3.5:4b"
                ),
                timeout_seconds=int(
                    os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")
                )
            ),
            rag_service=rag_service
        )

    if provider == "gemini":
        free_tier = os.getenv("GEMINI_FREE_TIER", "false").lower() == "true"
        if not free_tier:
            raise HTTPException(
                status_code=503, detail="Gemini free-tier access is not configured."
            )

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise HTTPException(
                status_code=503, detail="Gemini access is not configured."
            )

        limiter = get_gemini_limiter()
        return RecommendationService(
            GeminiProvider(
                api_key=api_key,
                model=os.getenv(
                    "GEMINI_MODEL", "gemini-3.1-flash-lite"
                ),
                free_tier=free_tier,
                timeout_seconds=int(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
            ),
            generation_limiter=limiter,
            rag_service=rag_service
        )

    if provider == "mock":
        return RecommendationService()

    raise ValueError(f"Unsupported LLM provider: {provider}")


def get_rag_service(
    llm_provider: str
) -> RAGService | None:

    enabled = os.getenv(
        "RAG_ENABLED", "false"
    ).lower() == "true"

    if not enabled or llm_provider == "mock":
        return None

    embedding_provider = os.getenv(
        "EMBEDDING_PROVIDER", "ollama"
    )

    if (llm_provider, embedding_provider) not in (
        ("ollama", "ollama"),
        ("gemini", "gemini")
    ):
        raise HTTPException(
            status_code=503,
            detail="Invalid RAG provider configuration."
        )

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="Knowledge database is not configured."
        )

    try:
        return RAGService(
            provider=get_embedding_provider(),
            repository=PostgresDocumentRepository(
                database_url
            ),
            min_similarity=float(
                os.getenv("RAG_MIN_SIMILARITY", "0.45")
            ),
            strategy=os.getenv(
                "RAG_RETRIEVAL_STRATEGY", "semantic"
            )
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=503,
            detail="RAG configuration is invalid."
        ) from exc
def get_document_repository() -> PostgresDocumentRepository:

    if not document_uploads_enabled():
        raise HTTPException(
            status_code=404,
            detail="Document management is disabled."
        )

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="Knowledge database is not configured."
        )

    return PostgresDocumentRepository(database_url)


def get_document_indexing_service() -> DocumentIndexingService:

    repository = get_document_repository()

    return DocumentIndexingService(
        provider=get_embedding_provider(),
        repository=repository
    )