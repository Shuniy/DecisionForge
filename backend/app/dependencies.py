from app.services.recommendation import RecommendationService


def get_recommendation_service() -> RecommendationService:
    return RecommendationService()