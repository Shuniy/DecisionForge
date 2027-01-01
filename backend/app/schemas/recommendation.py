from pydantic import BaseModel, Field, ConfigDict


class RecommendationResponse(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    recommendation: str = Field(
        min_length=1,
        max_length=1000
    )

    reasoning: str = Field(
        min_length=1,
        max_length=12000
    )


class ConversationTurn(BaseModel):
    requirements: str = Field(
        min_length=10,
        max_length=5000
    )

    response: RecommendationResponse


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    requirements: str = Field(
        min_length=10,
        max_length=5000
    )

    history: list[ConversationTurn] = Field(
        default_factory=list,
        max_length=5
    )