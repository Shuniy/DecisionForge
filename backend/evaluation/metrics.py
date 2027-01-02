from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass

from evaluation.dataset import EvaluationCase


Ranking = tuple[Sequence[str], Collection[str]]


def _validate_k(k: int) -> None:
    if type(k) is not int or k < 1:
        raise ValueError("K must be a positive integer.")


def _relevant_ranks(
    retrieved_sources: Sequence[str],
    relevant_sources: Collection[str],
    k: int
) -> list[int] | None:
    _validate_k(k)

    if not relevant_sources:
        return None

    top_sources = list(dict.fromkeys(retrieved_sources))[:k]
    relevant = set(relevant_sources)

    return [
        rank for rank, source in enumerate(top_sources, start=1)
        if source in relevant
    ]


def precision_at_k(
    retrieved_sources: Sequence[str],
    relevant_sources: Collection[str],
    k: int
) -> float | None:
    """Relevant documents in the deduplicated top K, divided by K."""
    ranks = _relevant_ranks(retrieved_sources, relevant_sources, k)
    return len(ranks) / k if ranks is not None else None


def recall_at_k(
    retrieved_sources: Sequence[str],
    relevant_sources: Collection[str],
    k: int
) -> float | None:
    """Relevant documents in the top K, divided by all relevant documents."""
    ranks = _relevant_ranks(retrieved_sources, relevant_sources, k)
    return len(ranks) / len(set(relevant_sources)) if ranks is not None else None


def hit_at_k(
    retrieved_sources: Sequence[str],
    relevant_sources: Collection[str],
    k: int
) -> float | None:
    """A per-case indicator of whether the top K contains a relevant document."""
    ranks = _relevant_ranks(retrieved_sources, relevant_sources, k)
    return float(bool(ranks)) if ranks is not None else None


def reciprocal_rank_at_k(
    retrieved_sources: Sequence[str],
    relevant_sources: Collection[str],
    k: int
) -> float | None:
    """The inverse rank of the first relevant document in the top K."""
    ranks = _relevant_ranks(retrieved_sources, relevant_sources, k)
    if ranks is None:
        return None
    return 1 / ranks[0] if ranks else 0.0


def _mean_defined(scores: Iterable[float | None]) -> float | None:
    defined = [score for score in scores if score is not None]
    return sum(defined) / len(defined) if defined else None


def hit_rate_at_k(rankings: Iterable[Ranking], k: int) -> float | None:
    """Mean hit indicator across rankings with relevance labels."""
    _validate_k(k)
    return _mean_defined(
        hit_at_k(retrieved, relevant, k)
        for retrieved, relevant in rankings
    )


def mrr_at_k(rankings: Iterable[Ranking], k: int) -> float | None:
    """Mean reciprocal rank across rankings with relevance labels."""
    _validate_k(k)
    return _mean_defined(
        reciprocal_rank_at_k(retrieved, relevant, k)
        for retrieved, relevant in rankings
    )


@dataclass(frozen=True)
class RetrievalSummary:
    k: int
    scored_case_count: int
    cases_without_relevance: tuple[str, ...]
    precision_at_k: float | None
    recall_at_k: float | None
    hit_rate_at_k: float | None
    mrr_at_k: float | None


def summarize_metrics(
    cases: Sequence[EvaluationCase],
    rankings: Mapping[str, Sequence[str]],
    k: int
) -> RetrievalSummary:
    """Summarize supplied document rankings by case ID.

    Each case requires a ranking entry, which can be empty.
    """
    _validate_k(k)
    ranked_cases: list[Ranking] = []
    cases_without_relevance = []

    for case in cases:
        retrieved = rankings[case.id]
        relevant = case.relevant_sources
        ranked_cases.append((retrieved, relevant))

        if not relevant:
            cases_without_relevance.append(case.id)

    return RetrievalSummary(
        k=k,
        scored_case_count=len(cases) - len(cases_without_relevance),
        cases_without_relevance=tuple(cases_without_relevance),
        precision_at_k=_mean_defined(
            precision_at_k(retrieved, relevant, k)
            for retrieved, relevant in ranked_cases
        ),
        recall_at_k=_mean_defined(
            recall_at_k(retrieved, relevant, k)
            for retrieved, relevant in ranked_cases
        ),
        hit_rate_at_k=hit_rate_at_k(ranked_cases, k),
        mrr_at_k=mrr_at_k(ranked_cases, k)
    )
