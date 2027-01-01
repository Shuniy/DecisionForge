import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.dependencies import get_recommendation_service
from app.schemas.recommendation import RecommendationResponse

client = TestClient(app)


def test_valid_recommendation():
    response = client.post(
        "/recommendations",
        json={"requirements": "Design an e-commerce application."}
    )

    assert response.status_code == 200
    assert response.json()["recommendation"] == "Modular monolith"


@pytest.mark.parametrize("payload", [
    {},
    {"requirements": ""},
    {"requirements": "Hello"},
    {"requirements": "a" * 5001}
])
def test_invalid_recommendation(payload):
    response = client.post(
        "/recommendations",
        json=payload
    )

    assert response.status_code == 422

class MockRecommendationService:

    def recommend(self, request):
        return RecommendationResponse(
            recommendation="Test architecture",
            reasoning="Test reasoning"
        )


@pytest.fixture
def mock_service():
    app.dependency_overrides[get_recommendation_service] = (
        lambda: MockRecommendationService()
    )

    yield

    app.dependency_overrides.pop(
        get_recommendation_service,
        None
    )


def test_mock_recommendation(mock_service):
    response = client.post(
        "/recommendations",
        json={"requirements": "Design an e-commerce application."}
    )

    assert response.status_code == 200
    assert response.json()["recommendation"] == "Test architecture"