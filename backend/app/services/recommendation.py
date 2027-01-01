from typing import Optional

from app.llm.provider import LLMProvider
from app.llm.prompts import (
    RECOMMENDATION_INSTRUCTIONS,
    build_user_prompt
)
from app.schemas.recommendation import (
    RecommendationRequest,
    RecommendationResponse
)

import logging
from time import perf_counter

logger = logging.getLogger(__name__)


class RecommendationService:

    def __init__(
        self,
        provider: Optional[LLMProvider] = None
    ):
        self.provider = provider

    def recommend(
        self,
        request: RecommendationRequest
    ) -> RecommendationResponse:

        if self.provider is None:
            return RecommendationResponse(
                recommendation="Modular monolith",
                reasoning="Placeholder recommendation for development."
            )

        prompt = build_user_prompt(request)

        start = perf_counter()

        result = self.provider.generate(
            RECOMMENDATION_INSTRUCTIONS,
            prompt,
            response_schema=RecommendationResponse.model_json_schema()
        )

        latency_ms = (perf_counter() - start) * 1000

        logger.info(
            "provider=%s model=%s input_tokens=%s "
            "output_tokens=%s thinking_tokens=%s "
            "latency_ms=%.2f estimated_api_cost_usd=%s",
            result.provider,
            result.model,
            result.input_tokens,
            result.output_tokens,
            result.thinking_tokens,
            latency_ms,
            result.estimated_api_cost_usd
        )

        return RecommendationResponse.model_validate_json(result.text)