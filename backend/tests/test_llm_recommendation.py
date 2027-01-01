from unittest.mock import Mock

from app.schemas.recommendation import RecommendationRequest
from app.services.recommendation import RecommendationService


def test_llm_recommendation():

    provider = Mock()
    provider.generate.return_value = (
        "Use a modular monolith with PostgreSQL."
    )

    service = RecommendationService(provider)

    response = service.recommend(
        RecommendationRequest(
            requirements="Design an e-commerce application."
        )
    )

    assert response.reasoning == (
        "Use a modular monolith with PostgreSQL."
    )

    provider.generate.assert_called_once()