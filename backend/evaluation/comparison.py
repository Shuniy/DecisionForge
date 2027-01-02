from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from statistics import median
from time import perf_counter
from typing import Generic, TypeVar
from uuid import UUID

import httpx
import psycopg
from ollama import ResponseError

from app.rag.embeddings import EmbeddingProvider, embed_query
from app.rag.retrieval import HybridSearchRepository, RetrievedChunk, fuse_rankings
from evaluation.dataset import EvaluationCase
from evaluation.metrics import (
    hit_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank_at_k,
    summarize_metrics
)


TOP_K = 3
CANDIDATE_K = 10
MIN_SIMILARITY = 0.45
STRATEGIES = ("semantic", "keyword", "hybrid")
VIEWS = ("unfiltered", "eligible")
RETRIEVAL_ERRORS = (
    psycopg.Error, httpx.RequestError, ResponseError, ConnectionError, ValueError
)

T = TypeVar("T")


@dataclass(frozen=True)
class Attempt(Generic[T]):
    value: T | None
    elapsed_ms: float | None
    error: str | None = None


def measure(operation: Callable[[], T], prior_ms: float = 0.0) -> Attempt[T]:
    start = perf_counter()

    try:
        result = operation()
        return Attempt(result, prior_ms + (perf_counter() - start) * 1000)
    except RETRIEVAL_ERRORS as exc:
        # Exception types are sufficient to record failures without connection details.
        return Attempt(
            None, prior_ms + (perf_counter() - start) * 1000, type(exc).__name__
        )


def eligible_single(search: Attempt[list[RetrievedChunk]]) -> Attempt[list[RetrievedChunk]]:
    if search.value is None:
        return search

    return measure(
        lambda: [
            result for result in search.value[:TOP_K]
            if result.similarity >= MIN_SIMILARITY
        ],
        prior_ms=search.elapsed_ms
    )


def ranking_record(
    case: EvaluationCase,
    attempt: Attempt[list[RetrievedChunk]],
    source_paths: Mapping[UUID, str]
) -> dict:
    record = {"elapsed_ms": attempt.elapsed_ms, "error": attempt.error}

    if attempt.value is None:
        return {**record, "ranking": None, "top_documents": None, "metrics": None}

    if any(result.document_id not in source_paths for result in attempt.value):
        return {
            **record, "error": "unmapped_document",
            "ranking": None, "top_documents": None, "metrics": None
        }

    ranking = [
        {
            "rank": rank,
            "source": source_paths[result.document_id],
            "document_id": str(result.document_id),
            "chunk_index": result.chunk.chunk_index,
            "page_number": result.chunk.page_number,
            "cosine_similarity": result.similarity
        }
        for rank, result in enumerate(attempt.value, start=1)
    ]
    sources = [item["source"] for item in ranking]
    relevant = case.relevant_sources

    return {
        **record,
        "ranking": ranking,
        "top_documents": list(dict.fromkeys(sources))[:TOP_K],
        "metrics": {
            "precision_at_k": precision_at_k(sources, relevant, TOP_K),
            "recall_at_k": recall_at_k(sources, relevant, TOP_K),
            "hit_at_k": hit_at_k(sources, relevant, TOP_K),
            "reciprocal_rank_at_k": reciprocal_rank_at_k(sources, relevant, TOP_K)
        }
    }


def compare_case(
    case: EvaluationCase,
    provider: EmbeddingProvider,
    repository: HybridSearchRepository,
    source_paths: Mapping[UUID, str]
) -> dict:
    embedding = measure(lambda: embed_query(case.question, provider))

    if embedding.value is None:
        semantic = keyword = Attempt(None, None, "query_embedding_failed")
    else:
        semantic = measure(lambda: repository.search(embedding.value, CANDIDATE_K))
        keyword = measure(lambda: repository.search_keywords(
            case.question, embedding.value, CANDIDATE_K
        ))

    if semantic.value is None or keyword.value is None:
        hybrid = eligible_hybrid = Attempt(None, None, "candidate_search_failed")
    else:
        rankings = [semantic.value, keyword.value]
        search_ms = semantic.elapsed_ms + keyword.elapsed_ms
        hybrid = measure(
            lambda: fuse_rankings(rankings, top_k=CANDIDATE_K),
            prior_ms=search_ms
        )
        eligible_hybrid = measure(
            lambda: fuse_rankings(
                rankings, top_k=TOP_K, min_similarity=MIN_SIMILARITY
            ),
            prior_ms=search_ms
        )

    strategies = {
        "semantic": (semantic, eligible_single(semantic)),
        "keyword": (keyword, eligible_single(keyword)),
        "hybrid": (hybrid, eligible_hybrid)
    }

    return {
        "id": case.id,
        "question": case.question,
        "category": case.category,
        "relevant_sources": case.relevant_sources,
        "query_embedding": {
            "elapsed_ms": embedding.elapsed_ms,
            "error": embedding.error
        },
        "strategies": {
            strategy: {
                view: ranking_record(case, attempt, source_paths)
                for view, attempt in zip(VIEWS, attempts)
            }
            for strategy, attempts in strategies.items()
        }
    }


def summarize_comparison(cases: list[EvaluationCase], records: list[dict]) -> dict:
    """Compare the matched successful cases across all strategies and views."""
    matched = [
        record for record in records
        if all(
            record["strategies"][strategy][view]["error"] is None
            for strategy in STRATEGIES for view in VIEWS
        )
    ]
    matched_ids = {record["id"] for record in matched}
    matched_cases = [case for case in cases if case.id in matched_ids]
    summary = {
        "matched_case_ids": [case.id for case in matched_cases],
        "excluded_case_ids": [case.id for case in cases if case.id not in matched_ids],
        "strategies": {}
    }

    for strategy in STRATEGIES:
        summary["strategies"][strategy] = {}
        for view in VIEWS:
            by_case = {
                record["id"]: record["strategies"][strategy][view]
                for record in records
            }
            rankings = {
                case.id: by_case[case.id]["top_documents"]
                for case in matched_cases
            }
            latencies = [by_case[case.id]["elapsed_ms"] for case in matched_cases]

            summary["strategies"][strategy][view] = {
                **asdict(summarize_metrics(matched_cases, rankings, TOP_K)),
                "median_retrieval_ms": median(latencies) if latencies else None,
                "failures": {
                    case_id: result["error"] for case_id, result in by_case.items()
                    if result["error"] is not None
                },
                "incomplete_recall_case_ids": [
                    case.id for case in matched_cases
                    if case.relevant_sources
                    and by_case[case.id]["metrics"]["recall_at_k"] < 1
                ],
                "unanswerable_with_results": [
                    case.id for case in matched_cases
                    if case.category == "unanswerable" and rankings[case.id]
                ],
                "ambiguous_with_off_label_results": [
                    case.id for case in matched_cases
                    if case.category == "ambiguous"
                    and set(rankings[case.id]) - set(case.relevant_sources)
                ],
                "ambiguous_missing_relevance": [
                    case.id for case in matched_cases
                    if case.category == "ambiguous"
                    and set(case.relevant_sources) - set(rankings[case.id])
                ]
            }

    return summary
