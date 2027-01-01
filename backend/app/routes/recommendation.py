from fastapi import APIRouter

from app.schemas.recommendation import (
    RecommendationRequest,
    RecommendationResponse
)
from app.services.recommendation import RecommendationService

router = APIRouter()
service = RecommendationService()


@router.post(
    "/recommendations",
    response_model=RecommendationResponse
)
def create_recommendation(request: RecommendationRequest):
    return service.recommend(request)