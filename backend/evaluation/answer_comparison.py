from collections import deque
from collections.abc import Mapping
from statistics import median
from time import perf_counter
from uuid import UUID

from pydantic import ValidationError

from app.llm.errors import LLMError
from app.llm.provider import LLMProvider
from app.llm.result import LLMResult
from app.rag.embeddings import EmbeddingProvider
from app.rag.retrieval import HybridSearchRepository
from app.rag.service import RAGContext, RAGError, RAGService
from app.schemas.recommendation import (
    RAGGeneratedResponse, RecommendationRequest, RecommendationResponse
)
from app.services.recommendation import RecommendationService
from evaluation.answer_checks import check_facts, pending_review
from evaluation.dataset import EvaluationCase


MODES = ("without_rag", "semantic_rag")
CATEGORIES = ("answerable", "ambiguous", "unanswerable")


def select_cases(cases: list[EvaluationCase], limit: int) -> list[EvaluationCase]:
    if type(limit) is not int or not 1 <= limit <= len(cases):
        raise ValueError("Case limit must be between 1 and the dataset size.")

    groups = [
        deque(case for case in cases if case.category == category)
        for category in CATEGORIES
    ]
    selected = []
    while len(selected) < limit:
        for group in groups:
            if group and len(selected) < limit:
                selected.append(group.popleft())
    return selected


class RecordedProvider:
    """Observe calls while forwarding the existing LLM provider interface."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider
        self.result: LLMResult | None = None
        self.attempts: list[dict] = []

    def generate(
        self, instructions: str, prompt: str, response_schema: dict | None = None
    ) -> LLMResult:
        start = perf_counter()
        error = None
        try:
            self.result = self.provider.generate(
                instructions, prompt, response_schema=response_schema
            )
            return self.result
        except Exception as exc:
            error = type(exc).__name__
            raise
        finally:
            self.attempts.append({
                "elapsed_ms": (perf_counter() - start) * 1000,
                "error": error
            })


class RecordedRAGService(RAGService):
    """Capture the exact semantic context supplied to RecommendationService."""

    def __init__(
        self,
        provider: EmbeddingProvider,
        repository: HybridSearchRepository
    ):
        super().__init__(provider, repository, min_similarity=0.45, strategy="semantic")
        self.context: RAGContext | None = None
        self.elapsed_ms: float | None = None

    def build_context(self, request: RecommendationRequest) -> RAGContext:
        start = perf_counter()
        try:
            self.context = super().build_context(request)
            return self.context
        finally:
            self.elapsed_ms = (perf_counter() - start) * 1000


def run_answer(
    case: EvaluationCase,
    provider: LLMProvider,
    rag_service: RecordedRAGService | None = None,
    source_paths: Mapping[UUID, str] | None = None
) -> dict:
    recorded = RecordedProvider(provider)
    service = RecommendationService(recorded, rag_service=rag_service)
    request = RecommendationRequest(requirements=case.question)
    start = perf_counter()
    response = None
    error = None

    try:
        response = service.recommend(request)
    except LLMError as exc:
        error = exc.code
    except RAGError:
        error = "retrieval_failed"
    elapsed_ms = (perf_counter() - start) * 1000

    result = recorded.result
    parsed = None
    structured_valid = None
    if result is not None:
        schema = RAGGeneratedResponse if rag_service else RecommendationResponse
        try:
            parsed = schema.model_validate_json(result.text)
            structured_valid = True
        except ValidationError:
            structured_valid = False

    evidence = []
    if rag_service:
        evidence = None
        if rag_service.context is not None:
            if source_paths is None:
                raise ValueError("A corpus source map is required for RAG evidence.")
            evidence = [
                {
                    **source.model_dump(mode="json"),
                    "source": source_paths[source.document_id]
                }
                for source in rag_service.context.sources.values()
            ]

    return {
        "status": "accepted" if response is not None else "failed",
        "error": error,
        "structured_output_valid": structured_valid,
        "raw_response": result.text if result is not None else None,
        "parsed_response": parsed.model_dump(mode="json") if parsed is not None else None,
        "accepted_response": response.model_dump(mode="json") if response is not None else None,
        "supplied_evidence": evidence,
        "total_latency_ms": elapsed_ms,
        "retrieval_latency_ms": rag_service.elapsed_ms if rag_service else None,
        "model_call_latency_ms": sum(attempt["elapsed_ms"] for attempt in recorded.attempts),
        "generation_attempts": recorded.attempts,
        "input_tokens": result.input_tokens if result is not None else None,
        "output_tokens": result.output_tokens if result is not None else None,
        "thinking_tokens": result.thinking_tokens if result is not None else None,
        "factual_checks": check_facts(case, parsed),
        "human_review": pending_review(
            case, with_rag=rag_service is not None,
            has_response=result is not None and bool(result.text.strip())
        )
    }


def compare_answers(
    cases: list[EvaluationCase],
    provider: LLMProvider,
    embedding_provider: EmbeddingProvider,
    repository: HybridSearchRepository,
    source_paths: Mapping[UUID, str]
) -> list[dict]:
    records = []
    for index, case in enumerate(cases):
        # Alternate which mode goes first to reduce a fixed warm-up advantage.
        order = MODES if index % 2 == 0 else MODES[::-1]
        modes = {}

        for mode in order:
            rag = (
                RecordedRAGService(embedding_provider, repository)
                if mode == "semantic_rag" else None
            )
            modes[mode] = run_answer(case, provider, rag, source_paths)

        records.append({
            "id": case.id,
            "question": case.question,
            "category": case.category,
            "expected_behavior": case.expected_behavior,
            "expected_response": case.expected_response,
            "reference_evidence": [item.model_dump() for item in case.evidence],
            "mode_order": order,
            "modes": modes
        })

    return records


def _median_defined(values: list[float | None]) -> float | None:
    defined = [value for value in values if value is not None]
    return median(defined) if defined else None


def summarize_answers(records: list[dict]) -> dict:
    paired = [
        record for record in records
        if all(record["modes"][mode]["status"] == "accepted" for mode in MODES)
    ]
    factual = [record for record in paired if record["category"] == "answerable"]
    summary = {
        "paired_accepted_case_ids": [record["id"] for record in paired],
        "paired_factual_case_ids": [record["id"] for record in factual],
        "modes": {}
    }

    for mode in MODES:
        results = [record["modes"][mode] for record in records]
        paired_results = [record["modes"][mode] for record in paired]
        checks = [record["modes"][mode]["factual_checks"] for record in factual]
        summary["modes"][mode] = {
            "case_count": len(results),
            "generation_attempts": sum(len(result["generation_attempts"]) for result in results),
            "structured_valid": sum(result["structured_output_valid"] is True for result in results),
            "structured_invalid": sum(result["structured_output_valid"] is False for result in results),
            "structured_unavailable": sum(result["structured_output_valid"] is None for result in results),
            "accepted_count": sum(result["status"] == "accepted" for result in results),
            "failures": {
                record["id"]: record["modes"][mode]["error"]
                for record in records if record["modes"][mode]["status"] == "failed"
            },
            "paired_markers_matched": sum(check["matched_count"] for check in checks),
            "paired_markers_total": sum(len(check["checks"]) for check in checks),
            "paired_median_latency_ms": _median_defined(
                [result["total_latency_ms"] for result in paired_results]
            ),
            "paired_median_input_tokens": _median_defined(
                [result["input_tokens"] for result in paired_results]
            ),
            "paired_median_output_tokens": _median_defined(
                [result["output_tokens"] for result in paired_results]
            ),
            "pending_review_count": sum(
                result["human_review"]["status"] == "pending" for result in results
            )
        }
    return summary
