import os

from fastapi import HTTPException

from app.access import get_gemini_limiter
from app.llm.ollama_provider import OllamaProvider
from app.llm.gemini_provider import GeminiProvider
from app.services.recommendation import RecommendationService


def get_recommendation_service() -> RecommendationService:

    provider = os.getenv("LLM_PROVIDER", "mock")

    if provider == "ollama":
        return RecommendationService(
            OllamaProvider(
                host=os.getenv(
                    "OLLAMA_HOST", "http://localhost:11434"
                ),
                model=os.getenv(
                    "OLLAMA_MODEL", "qwen2.5:3b"
                ),
                timeout_seconds=int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))
            )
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
            generation_limiter=limiter
        )

    if provider == "mock":
        return RecommendationService()

    raise ValueError(f"Unsupported LLM provider: {provider}")
