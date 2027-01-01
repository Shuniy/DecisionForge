from fastapi import APIRouter, Depends

from app.access import require_recommendation_access
from app.dependencies import get_recommendation_service
from app.schemas.recommendation import (
    CitedRecommendationResponse,
    RecommendationRequest,
    RecommendationResponse
)
from app.services.recommendation import RecommendationService

router = APIRouter()


@router.post(
    "/recommendations",
    response_model=CitedRecommendationResponse,
    dependencies=[Depends(require_recommendation_access)]
)
def create_recommendation(
    request: RecommendationRequest,
    service: RecommendationService = Depends(
        get_recommendation_service
    )
):
    return service.recommend(request)
