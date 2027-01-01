from fastapi import APIRouter, Depends

from app.dependencies import get_recommendation_service
from app.schemas.recommendation import (
    RecommendationRequest,
    RecommendationResponse
)
from app.services.recommendation import RecommendationService

router = APIRouter()


@router.post(
    "/recommendations",
    response_model=RecommendationResponse
)
def create_recommendation(
    request: RecommendationRequest,
    service: RecommendationService = Depends(
        get_recommendation_service
    )
):
    return service.recommend(request)