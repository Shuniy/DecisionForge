from pydantic import BaseModel, Field, ConfigDict


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    requirements: str = Field(
        min_length=10,
        max_length=5000
    )


class RecommendationResponse(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    recommendation: str = Field(
        min_length=1,
        description="Name of the recommended architecture"
    )

    reasoning: str = Field(
        min_length=1,
        description="Reasoning, alternatives and trade-offs"
    )