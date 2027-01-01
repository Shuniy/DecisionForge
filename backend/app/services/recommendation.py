
from app.schemas.recommendation import (
    RecommendationRequest,
    RecommendationResponse
)


class RecommendationService:

    def recommend(
        self,
        request: RecommendationRequest
    ) -> RecommendationResponse:

        return RecommendationResponse(
            recommendation="Modular monolith",
            reasoning="Placeholder recommendation for development."
        )