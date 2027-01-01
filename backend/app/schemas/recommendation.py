from pydantic import BaseModel, Field, ConfigDict


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    requirements: str = Field(
        min_length=10,
        max_length=5000
    )


class RecommendationResponse(BaseModel):
    recommendation: str
    reasoning: str