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

from app.schemas.recommendation import (
    RAGGeneratedResponse,
    CitedRecommendationResponse
)

from app.rag.service import InvalidCitationError

from pydantic import ValidationError

from app.rag.service import RAGService
from app.llm.prompts import RAG_INSTRUCTIONS

from app.llm.errors import LLMError
from app.llm.execution import generate_with_retry
from app.usage import UsageLimiter

import logging
from time import perf_counter

logger = logging.getLogger(__name__)


class RecommendationService:

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        generation_limiter: UsageLimiter | None = None,
        rag_service: RAGService | None = None
    ):
        self.provider = provider
        self.generation_limiter = generation_limiter
        self.rag_service = rag_service

    def recommend(
        self,
        request: RecommendationRequest
    ) -> RecommendationResponse:

        if self.provider is None:
            return RecommendationResponse(
                recommendation="Modular monolith",
                reasoning="Placeholder recommendation for development."
            )

        instructions = RECOMMENDATION_INSTRUCTIONS
        response_schema = RecommendationResponse.model_json_schema()
        rag_context = None

        if self.rag_service is not None:
            rag_context = self.rag_service.build_context(request)

            prompt = rag_context.prompt
            instructions += "\n\n" + RAG_INSTRUCTIONS
            response_schema = RAGGeneratedResponse.model_json_schema()

        else:
            prompt = build_user_prompt(request)

        start = perf_counter()

        try:
            result = generate_with_retry(
                self.provider,
                instructions,
                prompt,
                response_schema=response_schema,
                generation_limiter=self.generation_limiter
            )

        except LLMError as exc:
            logger.warning(
                "llm_error=%s latency_ms=%.2f",
                exc.code,
                (perf_counter() - start) * 1000
            )
            raise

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

        try:
            if rag_context is None:
                return RecommendationResponse.model_validate_json(
                    result.text
                )

            generated = RAGGeneratedResponse.model_validate_json(
                result.text
            )

            return CitedRecommendationResponse(
                recommendation=generated.recommendation,
                reasoning=generated.reasoning,
                citations=rag_context.resolve_citations(
                    generated.citation_ids
                )
            )

        except (ValidationError, InvalidCitationError) as exc:
            logger.warning("Invalid structured LLM response or citation")
            raise LLMError("invalid_response") from exc