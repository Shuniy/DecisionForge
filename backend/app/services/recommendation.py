from typing import Optional

from app.llm.provider import LLMProvider
from app.schemas.recommendation import (
    RecommendationRequest,
    RecommendationResponse
)


class RecommendationService:

    def __init__(
        self,
        provider: Optional[LLMProvider] = None
    ):
        self.provider = provider

    def recommend(
        self,
        request: RecommendationRequest
    ) -> RecommendationResponse:

        if self.provider is None:
            return RecommendationResponse(
                recommendation="Modular monolith",
                reasoning="Placeholder recommendation for development."
            )

        instructions = (
            "You are a software architect. "
            "Recommend a suitable architecture based on "
            "the user's requirements. Explain trade-offs "
            "and state important assumptions."
        )

        answer = self.provider.generate(
            instructions,
            request.requirements
        ).strip()

        if not answer:
            raise RuntimeError("The model returned no text.")

        return RecommendationResponse(
            recommendation="AI-generated recommendation",
            reasoning=answer
        )