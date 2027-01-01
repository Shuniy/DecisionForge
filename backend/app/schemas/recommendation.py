from pydantic import BaseModel, Field, ConfigDict
from uuid import UUID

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


class SourceCitation(BaseModel):
    source_id: str = Field(pattern=r"^S[1-3]$")
    document_id: UUID
    filename: str = Field(min_length=1, max_length=255)
    page_number: int | None
    chunk_index: int
    excerpt: str = Field(max_length=800)
    similarity: float = Field(ge=-1, le=1)


class RAGGeneratedResponse(RecommendationResponse):
    citation_ids: list[str] = Field(max_length=3)


class CitedRecommendationResponse(RecommendationResponse):
    citations: list[SourceCitation] = Field(
        default_factory=list,
        max_length=3
    )


class ConversationTurn(BaseModel):
    requirements: str = Field(
        min_length=10,
        max_length=5000
    )

    response: CitedRecommendationResponse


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
