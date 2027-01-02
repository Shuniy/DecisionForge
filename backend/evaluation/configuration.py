from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from statistics import mean, median
from typing import Literal
from uuid import UUID

from app.rag.embeddings import EmbeddingVector
from app.rag.retrieval import HybridSearchRepository, RetrievedChunk, fuse_rankings
from evaluation.comparison import Attempt, TOP_K, measure, ranking_record
from evaluation.dataset import EvaluationCase
from evaluation.metrics import summarize_metrics


EXCERPT_LIMIT = 800


@dataclass(frozen=True)
class Configuration:
    name: str
    control: str | None = None
    strategy: Literal["semantic", "hybrid"] = "hybrid"
    chunk_strategy: Literal["fixed", "paragraph"] = "fixed"
    chunk_size: int = 800
    overlap: int = 100
    top_k: int = 3
    candidate_k: int = 10
    min_similarity: float = 0.45

    def __post_init__(self):
        if self.strategy not in ("semantic", "hybrid") or self.chunk_strategy not in ("fixed", "paragraph"):
            raise ValueError("Invalid retrieval or chunk strategy.")
        if self.chunk_size <= 0 or not 0 <= self.overlap < self.chunk_size:
            raise ValueError("Invalid chunk configuration.")
        if self.chunk_strategy == "paragraph" and self.overlap:
            raise ValueError("Paragraph chunks require zero overlap.")
        if not 1 <= self.top_k <= self.candidate_k <= 50:
            raise ValueError("Invalid retrieval budgets.")
        if not -1 <= self.min_similarity <= 1:
            raise ValueError("Invalid similarity threshold.")

    @property
    def chunk_key(self) -> tuple[str, int, int]:
        return self.chunk_strategy, self.chunk_size, self.overlap


def configurations() -> list[Configuration]:
    baseline = Configuration("baseline")
    overlap_zero = replace(baseline, name="overlap_0", control="baseline", overlap=0)
    return [
        baseline,
        replace(baseline, name="chunk_400", control="baseline", chunk_size=400),
        replace(baseline, name="chunk_1200", control="baseline", chunk_size=1200),
        overlap_zero,
        replace(baseline, name="overlap_200", control="baseline", overlap=200),
        replace(overlap_zero, name="paragraph", control="overlap_0", chunk_strategy="paragraph"),
        replace(baseline, name="top_k_2", control="baseline", top_k=2),
        replace(baseline, name="top_k_5", control="baseline", top_k=5),
        replace(baseline, name="candidate_k_3", control="baseline", candidate_k=3),
        replace(baseline, name="candidate_k_5", control="baseline", candidate_k=5),
        replace(baseline, name="threshold_035", control="baseline", min_similarity=0.35),
        replace(baseline, name="threshold_060", control="baseline", min_similarity=0.60),
        replace(baseline, name="semantic", control="baseline", strategy="semantic")
    ]


def retrieve_configured(
    case: EvaluationCase,
    config: Configuration,
    embedding: EmbeddingVector,
    repository: HybridSearchRepository
) -> list[RetrievedChunk]:
    """Evaluate the current retrieval rules with configurable offline budgets."""
    if config.strategy == "semantic":
        return [
            result for result in repository.search(embedding, config.top_k)
            if result.similarity >= config.min_similarity
        ]

    semantic = repository.search(embedding, config.candidate_k)
    keyword = repository.search_keywords(case.question, embedding, config.candidate_k)
    return fuse_rankings(
        [semantic, keyword],
        top_k=config.top_k,
        min_similarity=config.min_similarity
    )


def evaluate_configuration(
    case: EvaluationCase,
    config: Configuration,
    embedding: EmbeddingVector | None,
    repository: HybridSearchRepository,
    source_paths: Mapping[UUID, str]
) -> dict:
    attempt = (
        measure(lambda: retrieve_configured(case, config, embedding, repository))
        if embedding is not None else Attempt(None, None, "query_embedding_failed")
    )
    # Keep the Phase 5.2 document metric cutoff (K=3) fixed across settings.
    record = ranking_record(case, attempt, source_paths)
    if record["error"] is not None:
        return {**record, "context": None, "reference_passages": None}

    selected = attempt.value
    excerpts = [
        (source_paths[result.document_id], result.chunk.text[:EXCERPT_LIMIT])
        for result in selected
    ]
    # The production evidence excerpt cap remains 800 characters.
    context = {
        "chunk_count": len(selected),
        "raw_chunk_chars": sum(len(result.chunk.text) for result in selected),
        "excerpt_chars": sum(len(excerpt) for _, excerpt in excerpts),
        "empty": not selected
    }
    reference_passages = [
        {
            "source": reference.source,
            "passage": reference.passage,
            "covered": any(
                source == reference.source
                and " ".join(reference.passage.split()) in " ".join(excerpt.split())
                for source, excerpt in excerpts
            )
        }
        for reference in case.evidence
    ]

    return {
        **record,
        "context": context,
        "reference_passages": reference_passages
    }


def summarize_configurations(
    cases: list[EvaluationCase],
    configs: list[Configuration],
    records: list[dict]
) -> dict:
    by_id = {record["id"]: record for record in records}
    matched = [
        case for case in cases
        if all(by_id[case.id]["configurations"][config.name]["error"] is None for config in configs)
    ]
    summary = {
        "matched_case_ids": [case.id for case in matched],
        "excluded_case_ids": [case.id for case in cases if case not in matched],
        "configurations": {}
    }

    for config in configs:
        results = {
            case.id: by_id[case.id]["configurations"][config.name] for case in matched
        }
        rankings = {case_id: record["top_documents"] for case_id, record in results.items()}
        contexts = [record["context"] for record in results.values()]
        passes = [
            passage for record in results.values() for passage in record["reference_passages"]
        ]
        empty_cases = [
            case.id for case in matched if results[case.id]["context"]["empty"]
        ]
        covered = sum(passage["covered"] for passage in passes)

        summary["configurations"][config.name] = {
            **asdict(summarize_metrics(matched, rankings, TOP_K)),
            "median_retrieval_ms": median(
                record["elapsed_ms"] for record in results.values()
            ) if results else None,
            "mean_context_chars": mean(context["excerpt_chars"] for context in contexts) if contexts else None,
            "mean_raw_chunk_chars": mean(context["raw_chunk_chars"] for context in contexts) if contexts else None,
            "mean_evidence_chunks": mean(context["chunk_count"] for context in contexts) if contexts else None,
            "empty_evidence_count": len(empty_cases),
            "empty_evidence_rate": len(empty_cases) / len(matched) if matched else None,
            "empty_evidence_case_ids": empty_cases,
            "labelled_empty_case_ids": [
                case.id for case in matched if case.relevant_sources and case.id in empty_cases
            ],
            "unanswerable_with_evidence": [
                case.id for case in matched
                if case.category == "unanswerable" and case.id not in empty_cases
            ],
            "reference_passages_covered": covered,
            "reference_passages_total": len(passes),
            "reference_passage_coverage": covered / len(passes) if passes else None,
            "failures": {
                case.id: by_id[case.id]["configurations"][config.name]["error"]
                for case in cases if by_id[case.id]["configurations"][config.name]["error"] is not None
            },
            "incomplete_recall_case_ids": [
                case.id for case in matched if case.relevant_sources
                and results[case.id]["metrics"]["recall_at_k"] < 1
            ],
            "incomplete_reference_case_ids": [
                case.id for case in matched
                if any(
                    not passage["covered"] for passage in results[case.id]["reference_passages"]
                )
            ]
        }
    return summary


def recommend_configuration(configs: list[Configuration], summary: dict) -> dict:
    scores = summary["configurations"]
    baseline = scores["baseline"]
    quality = ("recall_at_k", "mrr_at_k", "precision_at_k", "reference_passage_coverage")
    if summary["excluded_case_ids"] or any(baseline[key] is None for key in quality):
        return {"name": None, "status": "insufficient_matched_results"}

    candidates = [
        config for config in configs
        if all(scores[config.name][key] >= baseline[key] for key in quality)
        and len(scores[config.name]["labelled_empty_case_ids"]) <= len(baseline["labelled_empty_case_ids"])
        and len(scores[config.name]["unanswerable_with_evidence"]) <= len(baseline["unanswerable_with_evidence"])
    ]

    def order(config: Configuration) -> tuple:
        result = scores[config.name]
        return (
            -result["reference_passage_coverage"],
            -result["recall_at_k"],
            -result["mrr_at_k"],
            -result["precision_at_k"],
            len(result["unanswerable_with_evidence"]),
            result["mean_context_chars"],
            config.strategy == "hybrid",
            config.candidate_k if config.strategy == "hybrid" else 0,
            config.name != "baseline"
        )

    recommended = min(candidates, key=order)
    baseline_config = next(config for config in configs if config.name == "baseline")
    current_contract = [
        config for config in candidates
        if config.chunk_key == baseline_config.chunk_key
        and config.top_k == baseline_config.top_k
        and (config.strategy == "semantic" or config.candidate_k == baseline_config.candidate_k)
    ]
    compatible = min(current_contract, key=order)
    return {
        "name": recommended.name,
        "status": "exploratory",
        "current_contract_candidate": compatible.name,
        "eligible_configurations": [config.name for config in candidates],
        "rule": (
            "Preserve baseline document metrics and exact reference coverage; do not increase "
            "labelled empty evidence or unanswerable evidence. Prefer better reference coverage, "
            "then recall/MRR/precision, fewer unanswerable evidence cases, lower mean context, "
            "one search branch, lower hybrid candidate budget, and finally the baseline."
        )
    }
