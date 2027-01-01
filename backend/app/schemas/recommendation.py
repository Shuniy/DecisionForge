from pydantic import BaseModel


class RecommendationRequest(BaseModel):
    requirements: str


class RecommendationResponse(BaseModel):
    recommendation: str
    reasoning: str