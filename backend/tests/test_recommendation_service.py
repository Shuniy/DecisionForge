from app.schemas.recommendation import RecommendationRequest
from app.services.recommendation import RecommendationService


def test_recommendation_service():
    service = RecommendationService()

    request = RecommendationRequest(
        requirements="Design an e-commerce application."
    )

    response = service.recommend(request)

    assert response.recommendation == "Modular monolith"
    assert response.reasoning