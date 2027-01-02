import argparse
import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter

from dotenv import dotenv_values

from app.rag.embedding_providers import OllamaEmbeddingProvider
from app.rag.embeddings import DIMENSIONS
from app.rag.indexing import DocumentIndexingError
from evaluation.comparison import (
    CANDIDATE_K, MIN_SIMILARITY, RETRIEVAL_ERRORS, TOP_K,
    compare_case, summarize_comparison
)
from evaluation.corpus import create_repository, index_corpus
from evaluation.dataset import DATASET_PATH, load_dataset


DEFAULT_OUTPUT = Path(__file__).with_name("results") / "retrieval-comparison.json"
SETUP_ERRORS = RETRIEVAL_ERRORS + (DocumentIndexingError,)


def model_loaded(provider: OllamaEmbeddingProvider) -> bool:
    return any(
        model.model == provider.model or model.name == provider.model
        for model in provider.client.ps().models
    )


def format_score(value: float | None) -> str:
    return f"{value:.3f}" if value is not None else "—"


def render_report(report: dict, data_filename: str) -> str:
    config = report["configuration"]
    summary = report["summary"]
    lines = [
        "# Phase 5.3 — Local retrieval comparison",
        "",
        f"Run at {report['run_at_utc']}. [Full per-case records]({data_filename})",
        "",
        f"- Model: `{config['embedding_model_id']}`",
        f"- Ollama model digest: `{config['embedding_model_digest']}`",
        f"- PostgreSQL: {config['postgres_version']}, isolated schema `{config['schema']}`",
        f"- Dataset SHA-256: `{report['dataset_sha256']}`",
        f"- Chunks: fixed, {config['chunk_size']} characters, {config['chunk_overlap']} overlap",
        f"- Each search branch: up to {config['candidate_k']} candidate chunks. "
        f"Document metrics at K={config['document_k']}.",
        f"- Eligible view: up to {config['evidence_chunk_k']} chunks, "
        f"cosine similarity ≥ {config['min_similarity']}.",
        f"- Model loaded before indexing: {config['model_loaded_before_indexing']}; "
        f"before queries: {config['model_loaded_before_queries']}.",
        f"- Indexing: {report['indexing_ms']:.2f} ms. "
        f"Document embedding batches: {report['embedding_calls']['document_batches']}; "
        f"query embedding attempts: {report['embedding_calls']['query_attempts']}.",
        f"- Median query embedding: {format_score(report['median_query_embedding_ms'])} ms.",
        "",
        "## Corpus",
        "",
        "| Source | Chunks | SHA-256 |",
        "|---|---:|---|"
    ]

    for source in report["corpus"]:
        lines.append(f"| {source['source']} | {source['chunk_count']} | `{source['sha256']}` |")

    lines.extend([
        "",
        "## Document-level metrics",
        "",
        f"Matched cases: {len(summary['matched_case_ids'])} of {len(report['cases'])}. "
        "Metrics average labelled cases only. Latency includes all matched cases.",
        "",
        "| Strategy | View | Scored | Precision@3 | Recall@3 | Hit rate@3 | MRR@3 | Median retrieval ms | Failures |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|"
    ])

    for strategy, views in summary["strategies"].items():
        for view, scores in views.items():
            lines.append(
                f"| {strategy} | {view} | {scores['scored_case_count']} | "
                f"{format_score(scores['precision_at_k'])} | "
                f"{format_score(scores['recall_at_k'])} | "
                f"{format_score(scores['hit_rate_at_k'])} | "
                f"{format_score(scores['mrr_at_k'])} | "
                f"{format_score(scores['median_retrieval_ms'])} | {len(scores['failures'])} |"
            )

    matched = [
        record for record in report["cases"]
        if record["id"] in summary["matched_case_ids"]
    ]
    keyword_empty = sum(
        not record["strategies"]["keyword"]["unfiltered"]["ranking"]
        for record in matched
    )
    lines.extend([
        "",
        "## Observations",
        "",
        f"- The keyword branch returned no chunks for {keyword_empty} of "
        f"{len(matched)} matched questions. The existing full-text query passes each "
        "natural-language question unchanged to PostgreSQL's websearch_to_tsquery. "
        "Its multi-term matching can reduce coverage for long questions."
    ])
    for view in ("unfiltered", "eligible"):
        same_documents = sum(
            record["strategies"]["semantic"][view]["top_documents"]
            == record["strategies"]["hybrid"][view]["top_documents"]
            for record in matched
        )
        lines.append(
            f"- Semantic and hybrid returned identical ordered top-document lists for "
            f"{same_documents} of {len(matched)} matched cases in the {view} view."
        )
    lines.append(
        f"- The corpus contains {len(report['corpus'])} documents and "
        f"{sum(source['chunk_count'] for source in report['corpus'])} chunks. "
        f"At document K={config['document_k']}, high recall is attainable on this small corpus."
    )

    lines.extend([
        "",
        "## Retrieval gaps and ambiguous/unanswerable cases",
        "",
        "Unanswerable cases have no relevance labels. Retrieval presence is tracked "
        "separately from the metric averages. Off-label results refer to the dataset labels.",
        "",
        "| Strategy | View | Incomplete recall | Unanswerable with results | Ambiguous off-label | Ambiguous missing relevance |",
        "|---|---|---|---|---|---|"
    ])

    for strategy, views in summary["strategies"].items():
        for view, scores in views.items():
            fields = (
                "incomplete_recall_case_ids",
                "unanswerable_with_results",
                "ambiguous_with_off_label_results",
                "ambiguous_missing_relevance"
            )
            values = " | ".join(", ".join(scores[field]) or "—" for field in fields)
            lines.append(f"| {strategy} | {view} | {values} |")

    lines.extend(["", "## Failures", ""])
    if summary["excluded_case_ids"]:
        lines.append("Excluded from matched metrics: " + ", ".join(summary["excluded_case_ids"]))
        for strategy, views in summary["strategies"].items():
            for view, scores in views.items():
                for case_id, error in scores["failures"].items():
                    lines.append(f"- {case_id}, {strategy}/{view}: {error}")
    else:
        lines.append("All cases completed both views of all three strategies.")

    lines.extend([
        "",
        "## Method and limitations",
        "",
        "- The unfiltered semantic and keyword lists retain their first 10 candidate chunks; "
        "hybrid fuses those lists with the existing RRF implementation and retains up to 10. "
        "All three document rankings collapse duplicate paths before metric K.",
        "- Semantic eligibility takes the first three chunks and applies the threshold. "
        "Hybrid eligibility applies the threshold during RRF and then takes three chunks. "
        "The keyword eligible view applies the analogous top-three threshold for comparison.",
        "- Keyword candidates are ordered by PostgreSQL full-text rank with cosine-distance "
        "tie-breaking. Cosine scores are recorded for every returned chunk, including keyword "
        "results. The unfiltered keyword view applies no cosine eligibility cutoff.",
        "- Query embeddings are shared. Retrieval elapsed time excludes embedding and "
        "report construction. Hybrid time is the sum of the two measured searches and its "
        "measured fusion; eligible times also reflect their filtering or fusion.",
        "- Searches ran sequentially in dataset order, semantic then keyword, after indexing. "
        "Database caches were not flushed or controlled; there was no separate warm-up. "
        "Latency is exploratory and depends on the local machine and order.",
        "- This small corpus has document labels. A retrieved relevant document can still "
        "contain the wrong chunk. Off-label or unanswerable retrieval does not establish "
        "answer correctness or hallucination.",
        "- No LLM generation was used.",
        ""
    ])
    return "\n".join(lines)


def run_comparison(password: str) -> dict:
    dataset = load_dataset()
    provider = OllamaEmbeddingProvider(host="http://127.0.0.1:11434")
    installed = next(
        (
            model for model in provider.client.list().models
            if model.model == provider.model or model.name == provider.model
        ),
        None
    )
    if installed is None:
        raise ValueError("The local embedding model must be installed.")

    loaded_before_indexing = model_loaded(provider)
    repository, schema, postgres_version = create_repository(password)
    start = perf_counter()
    corpus = index_corpus(dataset, provider, repository)
    indexing_ms = (perf_counter() - start) * 1000
    loaded_before_queries = model_loaded(provider)
    source_paths = {source.document_id: source.source for source in corpus}
    records = [
        compare_case(case, provider, repository, source_paths)
        for case in dataset.cases
    ]
    embedding_times = [
        record["query_embedding"]["elapsed_ms"] for record in records
        if record["query_embedding"]["error"] is None
    ]

    return {
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "configuration": {
            "embedding_model_id": provider.model_id,
            "embedding_model_digest": installed.digest,
            "embedding_dimensions": DIMENSIONS,
            "postgres_version": postgres_version,
            "schema": schema,
            "chunk_strategy": "fixed",
            "chunk_size": 800,
            "chunk_overlap": 100,
            "embedding_batch_size": 16,
            "candidate_k": CANDIDATE_K,
            "document_k": TOP_K,
            "evidence_chunk_k": TOP_K,
            "min_similarity": MIN_SIMILARITY,
            "model_loaded_before_indexing": loaded_before_indexing,
            "model_loaded_before_queries": loaded_before_queries,
            "timing_order": "dataset order; one embedding, semantic search, keyword search, fusion"
        },
        "dataset_sha256": sha256(DATASET_PATH.read_bytes()).hexdigest(),
        "corpus": [
            {**asdict(source), "document_id": str(source.document_id)}
            for source in corpus
        ],
        "indexing_ms": indexing_ms,
        "embedding_calls": {
            "document_batches": sum((source.chunk_count + 15) // 16 for source in corpus),
            "query_attempts": len(records),
            "query_failures": sum(record["query_embedding"]["error"] is not None for record in records)
        },
        "median_query_embedding_ms": median(embedding_times) if embedding_times else None,
        "cases": records,
        "summary": summarize_comparison(dataset.cases, records)
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare local retrieval strategies.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.output.suffix != ".json":
        parser.error("--output must be a JSON path.")

    config = dotenv_values(Path(__file__).with_name(".env"))
    password = os.getenv("EVALUATION_POSTGRES_PASSWORD") or config.get("EVALUATION_POSTGRES_PASSWORD")
    if not password:
        parser.error("Set EVALUATION_POSTGRES_PASSWORD for the evaluation database.")

    try:
        report = run_comparison(password)
    except SETUP_ERRORS as exc:
        print(f"Evaluation setup failed: {type(exc).__name__}.")
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    args.output.with_suffix(".md").write_text(
        render_report(report, args.output.name), encoding="utf-8"
    )
    print(f"Reports saved to {args.output} and {args.output.with_suffix('.md')}")
    return int(bool(report["summary"]["excluded_case_ids"]))


if __name__ == "__main__":
    raise SystemExit(main())
