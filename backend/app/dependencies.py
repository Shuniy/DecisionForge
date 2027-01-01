import os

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
                )
            )
        )

    if provider == "gemini":
        free_tier=os.getenv("GEMINI_FREE_TIER", "false").lower() == "true"
        return RecommendationService(
            GeminiProvider(
                api_key=os.environ["GEMINI_API_KEY"],
                model=os.getenv(
                    "GEMINI_MODEL", "gemini-3.1-flash-lite"
                ), 
                free_tier=free_tier
            )
        )

    if provider == "mock":
        return RecommendationService()

    raise ValueError(f"Unsupported LLM provider: {provider}")