from typing import Optional

from app.llm.provider import LLMProvider
from app.llm.prompts import RECOMMENDATION_INSTRUCTIONS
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

        answer = self.provider.generate(
            RECOMMENDATION_INSTRUCTIONS,
            request.requirements,
            response_schema=(
                RecommendationResponse.model_json_schema()
            )
        )

        return RecommendationResponse.model_validate_json(answer)