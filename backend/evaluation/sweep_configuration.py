import argparse
import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter
from uuid import UUID

from dotenv import dotenv_values
from psycopg.conninfo import make_conninfo

from app.rag.chunking import chunk_document
from app.rag.embedding_providers import OllamaEmbeddingProvider
from app.rag.embeddings import EmbeddingProvider, embed_chunks, embed_query
from app.rag.indexing import MAX_INDEX_CHUNKS
from app.rag.ingestion import ingest_document
from app.rag.repository import PostgresDocumentRepository
from evaluation.comparison import RETRIEVAL_ERRORS, TOP_K, measure
from evaluation.configuration import (
    EXCERPT_LIMIT, Configuration, configurations, evaluate_configuration,
    recommend_configuration, summarize_configurations
)
from evaluation.corpus import IndexedSource, create_repository, open_corpus_snapshot
from evaluation.dataset import CORPUS_ROOT, DATASET_PATH, EvaluationDataset, load_dataset


RESULTS = Path(__file__).with_name("results")
DEFAULT_CORPUS = RESULTS / "retrieval-comparison.json"
DEFAULT_OUTPUT = RESULTS / "configuration-comparison.json"


@dataclass(frozen=True)
class PreparedCorpus:
    repository: PostgresDocumentRepository
    source_paths: dict[UUID, str]
    metadata: dict


def index_variant(
    dataset: EvaluationDataset,
    provider: EmbeddingProvider,
    repository: PostgresDocumentRepository,
    config: Configuration
) -> list[IndexedSource]:
    sources = []
    for source in dataset.corpus:
        content = (CORPUS_ROOT / source).read_bytes()
        document = ingest_document(Path(source).name, content)
        chunks = chunk_document(
            document, chunk_size=config.chunk_size, overlap=config.overlap,
            strategy=config.chunk_strategy
        )
        if not chunks or len(chunks) > MAX_INDEX_CHUNKS:
            raise ValueError("Invalid document chunk count.")
        embedded = embed_chunks(chunks, provider, batch_size=16)
        document_id = repository.save_document(embedded)
        sources.append(IndexedSource(
            source=source,
            document_id=document_id,
            sha256=sha256(content).hexdigest(),
            chunk_count=len(chunks),
            embedding_model=provider.model_id
        ))
    return sources


def prepare_corpora(
    password: str,
    dataset: EvaluationDataset,
    provider: EmbeddingProvider,
    model_digest: str,
    snapshot: dict,
    configs: list[Configuration]
) -> dict[tuple[str, int, int], PreparedCorpus]:
    baseline = next(config for config in configs if config.name == "baseline")
    repository, source_paths = open_corpus_snapshot(
        password, dataset, snapshot, provider.model_id, model_digest
    )
    snapshot_config = snapshot["configuration"]
    prepared = {
        baseline.chunk_key: PreparedCorpus(repository, source_paths, {
            "schema": snapshot_config["schema"],
            "reused_snapshot": True,
            "chunk_strategy": baseline.chunk_strategy,
            "chunk_size": baseline.chunk_size,
            "overlap": baseline.overlap,
            "postgres_version": snapshot_config["postgres_version"],
            "indexing_ms": None,
            "embedding_batches": 0,
            "corpus": snapshot["corpus"]
        })
    }

    for config in configs:
        if config.chunk_key in prepared:
            continue

        repository, schema, version = create_repository(password)
        start = perf_counter()
        sources = index_variant(dataset, provider, repository, config)
        indexing_ms = (perf_counter() - start) * 1000
        readonly = PostgresDocumentRepository(make_conninfo(
            repository.database_url,
            options=f"-csearch_path={schema},public -cdefault_transaction_read_only=on"
        ))
        prepared[config.chunk_key] = PreparedCorpus(
            readonly,
            {source.document_id: source.source for source in sources},
            {
                "schema": schema,
                "reused_snapshot": False,
                "chunk_strategy": config.chunk_strategy,
                "chunk_size": config.chunk_size,
                "overlap": config.overlap,
                "postgres_version": version,
                "indexing_ms": indexing_ms,
                "embedding_batches": sum((source.chunk_count + 15) // 16 for source in sources),
                "corpus": [
                    {**asdict(source), "document_id": str(source.document_id)}
                    for source in sources
                ]
            }
        )
    return prepared


def run_queries(
    dataset: EvaluationDataset,
    provider: EmbeddingProvider,
    configs: list[Configuration],
    corpora: dict[tuple[str, int, int], PreparedCorpus]
) -> list[dict]:
    records = []
    for index, case in enumerate(dataset.cases):
        embedding = measure(lambda: embed_query(case.question, provider))
        offset = index % len(configs)
        order = configs[offset:] + configs[:offset]
        results = {}

        for config in order:
            corpus = corpora[config.chunk_key]
            results[config.name] = evaluate_configuration(
                case, config, embedding.value, corpus.repository, corpus.source_paths
            )

        records.append({
            "id": case.id,
            "question": case.question,
            "category": case.category,
            "relevant_sources": case.relevant_sources,
            "query_embedding": {"elapsed_ms": embedding.elapsed_ms, "error": embedding.error},
            "configuration_order": [config.name for config in order],
            "configurations": results
        })
    return records


def run_sweep(password: str, snapshot_path: Path) -> dict:
    dataset = load_dataset()
    configs = configurations()
    provider = OllamaEmbeddingProvider("http://127.0.0.1:11434")
    installed = next(
        (
            model for model in provider.client.list().models
            if model.model == provider.model or model.name == provider.model
        ), None
    )
    if installed is None or not installed.digest:
        raise ValueError("The local embedding model must be installed.")

    loaded_before = [model.model or model.name for model in provider.client.ps().models]
    snapshot_bytes = snapshot_path.read_bytes()
    snapshot = json.loads(snapshot_bytes)
    corpora = prepare_corpora(password, dataset, provider, installed.digest, snapshot, configs)
    records = run_queries(dataset, provider, configs, corpora)
    summary = summarize_configurations(dataset.cases, configs, records)
    query_times = [
        record["query_embedding"]["elapsed_ms"] for record in records
        if record["query_embedding"]["error"] is None
    ]
    case_ids = [case.id for case in dataset.cases]

    return {
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_sha256": sha256(DATASET_PATH.read_bytes()).hexdigest(),
        "baseline_snapshot_sha256": sha256(snapshot_bytes).hexdigest(),
        "embedding_model_id": provider.model_id,
        "embedding_model_digest": installed.digest,
        "document_metric_k": TOP_K,
        "excerpt_limit": EXCERPT_LIMIT,
        "loaded_models_before": loaded_before,
        "baseline_basis": "Current local RAG configuration: hybrid, threshold 0.45; existing chunk and candidate budgets.",
        "tuning_case_ids": case_ids,
        "evaluation_case_ids": case_ids,
        "held_out_case_ids": [],
        "full_corpus_chars": sum(
            len((CORPUS_ROOT / source).read_text(encoding="utf-8"))
            for source in dataset.corpus
        ),
        "indexes": [corpus.metadata for corpus in corpora.values()],
        "embedding_calls": {
            "document_batches": sum(corpus.metadata["embedding_batches"] for corpus in corpora.values()),
            "query_attempts": len(records),
            "query_failures": sum(record["query_embedding"]["error"] is not None for record in records)
        },
        "median_query_embedding_ms": median(query_times) if query_times else None,
        "configurations": [
            {**asdict(config), "schema": corpora[config.chunk_key].metadata["schema"]}
            for config in configs
        ],
        "cases": records,
        "summary": summary,
        "recommendation": recommend_configuration(configs, summary)
    }


def format_value(value: float | None, digits: int = 3) -> str:
    return f"{value:.{digits}f}" if value is not None else "—"


def render_report(report: dict, data_filename: str) -> str:
    summary = report["summary"]
    scores = summary["configurations"]
    configs = {config["name"]: config for config in report["configurations"]}
    lines = [
        "# Phase 5.6 — Retrieval configuration experiments",
        "",
        f"Run at {report['run_at_utc']}. [Full records]({data_filename})",
        "",
        f"- {report['baseline_basis']}",
        f"- Embedding model: `{report['embedding_model_id']}` "
        f"(`{report['embedding_model_digest']}`).",
        f"- Dataset SHA-256: `{report['dataset_sha256']}`.",
        f"- Baseline snapshot SHA-256: `{report['baseline_snapshot_sha256']}`.",
        f"- {len(report['tuning_case_ids'])} tuning cases and "
        f"{len(report['evaluation_case_ids'])} evaluation cases; all cases overlap, no held-out set.",
        f"- Document metric K={report['document_metric_k']}, independent of the evidence chunk budget.",
        f"- {report['embedding_calls']['document_batches']} document embedding batches, "
        f"{report['embedding_calls']['query_attempts']} shared query embedding attempts.",
        f"- Median query embedding time: {format_value(report['median_query_embedding_ms'])} ms.",
        "",
        "## Configuration and isolated corpus",
        "",
        "| Name | Control | Retrieval | Chunk strategy | Size | Overlap | Top-K | Candidate K | Threshold |",
        "|---|---|---|---|---:|---:|---:|---:|---:|"
    ]
    for name, config in configs.items():
        lines.append(
            f"| {name} | {config['control'] or '—'} | {config['strategy']} | "
            f"{config['chunk_strategy']} | {config['chunk_size']} | {config['overlap']} | "
            f"{config['top_k']} | {config['candidate_k'] if config['strategy'] == 'hybrid' else '—'} | "
            f"{config['min_similarity']:.2f} |"
        )

    lines.extend([
        "",
        "Each variant differs in one parameter from its listed control. Paragraph chunks "
        "use the fixed zero-overlap experiment as the control. Candidate K applies only to hybrid retrieval.",
        "",
        "| Chunk configuration | Schema | Documents | Chunks | New embedding batches |",
        "|---|---|---:|---:|---:|"
    ])
    for index in report["indexes"]:
        lines.append(
            f"| {index['chunk_strategy']} {index['chunk_size']}/{index['overlap']} | "
            f"`{index['schema']}` | {len(index['corpus'])} | "
            f"{sum(source['chunk_count'] for source in index['corpus'])} | {index['embedding_batches']} |"
        )

    lines.extend([
        "",
        "## Matched measurements",
        "",
        f"{len(summary['matched_case_ids'])} of {len(report['cases'])} cases completed all settings. "
        f"Document metrics include {scores['baseline']['scored_case_count']} matched labelled cases; "
        f"{len(scores['baseline']['cases_without_relevance'])} cases have no relevance labels. "
        "Exact reference coverage counts "
        "full labelled passages contained in a selected excerpt. Context and latency use all matched cases.",
        "",
        "| Configuration | Precision@3 | Recall@3 | MRR@3 | Passage coverage | Median retrieval ms | Mean context chars | Empty evidence | Unanswerable with evidence |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
    ])
    for name, result in scores.items():
        lines.append(
            f"| {name} | {format_value(result['precision_at_k'])} | "
            f"{format_value(result['recall_at_k'])} | {format_value(result['mrr_at_k'])} | "
            f"{result['reference_passages_covered']}/{result['reference_passages_total']} | "
            f"{format_value(result['median_retrieval_ms'], 2)} | "
            f"{format_value(result['mean_context_chars'], 1)} | {result['empty_evidence_count']}/"
            f"{len(summary['matched_case_ids'])} | {len(result['unanswerable_with_evidence'])} |"
        )

    if not summary["excluded_case_ids"] and scores["baseline"]["recall_at_k"] is not None:
        lines.extend([
            "",
            "### Changes relative to each control",
            "",
            "Positive or negative differences below use the measured values from the listed control.",
            "",
            "| Configuration | Control | Δ recall@3 | Δ MRR@3 | Δ covered passages | Δ mean context chars | Δ empty cases |",
            "|---|---|---:|---:|---:|---:|---:|"
        ])
        for name, config in configs.items():
            if config["control"] is None:
                continue
            result, control = scores[name], scores[config["control"]]
            lines.append(
                f"| {name} | {config['control']} | "
                f"{result['recall_at_k'] - control['recall_at_k']:+.3f} | "
                f"{result['mrr_at_k'] - control['mrr_at_k']:+.3f} | "
                f"{result['reference_passages_covered'] - control['reference_passages_covered']:+d} | "
                f"{result['mean_context_chars'] - control['mean_context_chars']:+.1f} | "
                f"{result['empty_evidence_count'] - control['empty_evidence_count']:+d} |"
            )

    lines.extend(["", "### Retrieval gaps and failures", ""])
    for name, result in scores.items():
        missed = ", ".join(result["incomplete_recall_case_ids"]) or "none"
        missing_passages = ", ".join(result["incomplete_reference_case_ids"]) or "none"
        empty = ", ".join(result["empty_evidence_case_ids"]) or "none"
        failures = ", ".join(f"{case_id}: {error}" for case_id, error in result["failures"].items()) or "none"
        lines.append(
            f"- {name}: incomplete document recall {missed}; incomplete reference coverage "
            f"{missing_passages}; empty evidence {empty}; errors {failures}."
        )

    lines.extend(["", "## Exploratory recommendation", ""])
    recommended = report["recommendation"]
    if recommended["name"] is None:
        lines.append("Insufficient matched results to recommend a setting.")
    else:
        name = recommended["name"]
        config = configs[name]
        result, baseline = scores[name], scores["baseline"]
        compatible_name = recommended["current_contract_candidate"]
        compatible = configs[compatible_name]
        compatible_scores = scores[compatible_name]
        lines.extend([
            f"Recommended setting for further offline evaluation: **{name}**.",
            f"- {config['strategy']} retrieval, {config['chunk_strategy']} {config['chunk_size']}/"
            f"{config['overlap']} chunks, top-K {config['top_k']}, candidate K "
            f"{config['candidate_k'] if config['strategy'] == 'hybrid' else 'not applicable'}, "
            f"threshold {config['min_similarity']:.2f}.",
            f"- Recall@3 {format_value(baseline['recall_at_k'])} → {format_value(result['recall_at_k'])}; "
            f"MRR@3 {format_value(baseline['mrr_at_k'])} → {format_value(result['mrr_at_k'])}; "
            f"reference coverage {baseline['reference_passages_covered']}/{baseline['reference_passages_total']} "
            f"→ {result['reference_passages_covered']}/{result['reference_passages_total']}.",
            f"- Mean context {format_value(baseline['mean_context_chars'], 1)} → "
            f"{format_value(result['mean_context_chars'], 1)} characters; median retrieval "
            f"{format_value(baseline['median_retrieval_ms'], 2)} → "
            f"{format_value(result['median_retrieval_ms'], 2)} ms.",
            f"- Selection rule: {recommended['rule']}",
            f"- Within the existing application chunk and citation budgets, the preferred tested "
            f"setting is **{compatible_name}** ({compatible['strategy']} retrieval, "
            f"threshold {compatible['min_similarity']:.2f}). It measured "
            f"recall@3 {format_value(compatible_scores['recall_at_k'])}, "
            f"reference coverage {compatible_scores['reference_passages_covered']}/"
            f"{compatible_scores['reference_passages_total']}, and median retrieval "
            f"{format_value(compatible_scores['median_retrieval_ms'], 2)} ms.",
            "- This recommendation is specific to the tested local configurations and overlapping dataset."
        ])

    lines.extend([
        "",
        "## Method, trade-offs and limitations",
        "",
        "- Searches use the existing exact pgvector and PostgreSQL full-text implementations, "
        "RRF and semantic eligibility. Each configuration performs its own searches with the "
        "same cached query vector; measured retrieval time excludes the shared embedding and reporting.",
        "- The baseline index is read-only and reused. Changed chunk settings create a fresh "
        "isolated schema once per distinct configuration. Top-K, candidate and threshold changes "
        "reuse the same index.",
        f"- Context measures the sum of evidence excerpt characters after the existing {report['excerpt_limit']}"
        "-character per-chunk cap, retaining repeated text across overlapping chunks. "
        f"The full source files total {report['full_corpus_chars']} characters; no-RAG has no supplied evidence. "
        "Characters are a context-size proxy, with no new generation/token measurements.",
        "- Larger chunks can improve document-level retrieval while truncating a relevant passage; "
        "smaller chunks and overlap affect the number and completeness of available excerpts. "
        "Higher thresholds and smaller budgets can remove labelled evidence, whereas lower thresholds "
        "can supply more unlabelled context.",
        "- Unanswerable cases have no document relevance labels. Empty evidence frequency and "
        "unanswerable evidence presence are retrieval-level signals; semantic abstention remains unreviewed.",
        "- Configurations ran sequentially with a rotating order per question, after indexing. "
        "Database caches were not flushed, no separate warm-up or repeated timing run was used. "
        "Latency is exploratory.",
        "- Top-K above three is an offline context experiment. The application still caps evidence "
        "and citation IDs at three. No production default was changed.",
        "- All 15 questions are shared between tuning and evaluation. The four-document corpus "
        "is too small for a held-out comparison or confidence in generalization.",
        "- No LLM generation or Gemini calls were made. The Step 5.4 answer evaluation "
        "remains the separate with/without-RAG generation baseline.",
        ""
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local one-parameter retrieval configuration experiments.")
    parser.add_argument("--corpus-report", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.output.suffix != ".json":
        parser.error("--output must be a JSON path.")
    if args.output.resolve() == args.corpus_report.resolve():
        parser.error("Use a separate output path for the configuration report.")

    config = dotenv_values(Path(__file__).with_name(".env"))
    password = os.getenv("EVALUATION_POSTGRES_PASSWORD") or config.get("EVALUATION_POSTGRES_PASSWORD")
    if not password:
        parser.error("Set EVALUATION_POSTGRES_PASSWORD for the evaluation database.")

    try:
        report = run_sweep(password, args.corpus_report)
    except RETRIEVAL_ERRORS as exc:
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
