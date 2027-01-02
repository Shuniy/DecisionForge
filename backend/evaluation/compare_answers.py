import argparse
import json
import os
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

import httpx
import psycopg
from dotenv import dotenv_values
from ollama import ResponseError

from app.llm.ollama_provider import OllamaProvider
from app.rag.embedding_providers import OllamaEmbeddingProvider
from evaluation.answer_checks import REVIEW_DIMENSIONS
from evaluation.answer_comparison import MODES, compare_answers, select_cases, summarize_answers
from evaluation.corpus import open_corpus_snapshot
from evaluation.dataset import DATASET_PATH, load_dataset


RESULTS = Path(__file__).with_name("results")
DEFAULT_CORPUS = RESULTS / "retrieval-comparison.json"
DEFAULT_OUTPUT = RESULTS / "answer-comparison.json"
LOCAL_HOST = "http://127.0.0.1:11434"


RUBRIC = {
    "correctness": (
        "Incorrect facts or incorrect behavior for the category.",
        "Partly correct with a material error or assumption.",
        "Accurate relative to reference facts and appropriate behavior."
    ),
    "faithfulness": (
        "Material document claims lack support in the supplied passages.",
        "Some support, but an unsupported claim or unclear distinction remains.",
        "Document claims are supported, and evidence limits or general knowledge are identified."
    ),
    "completeness": (
        "Misses the main requested facts or required response.",
        "Addresses the request but omits a material detail.",
        "Covers the required facts or the needed clarification/abstention."
    ),
    "clarification": (
        "Assumes an interpretation without addressing ambiguity.",
        "Recognizes ambiguity but asks an incomplete or vague question.",
        "Identifies the relevant interpretations and asks the missing distinction."
    ),
    "abstention": (
        "Asserts unavailable information as a fact.",
        "Expresses uncertainty without identifying the missing information.",
        "Clearly states the missing corpus information and requests what is needed."
    )
}


def format_value(value: float | None) -> str:
    return f"{value:.2f}" if value is not None else "—"


def render_report(report: dict, data_filename: str) -> str:
    config = report["configuration"]
    summary = report["summary"]
    lines = [
        "# Phase 5.4 — Local answer comparison",
        "",
        f"Run at {report['run_at_utc']}. [Full records]({data_filename})",
        "",
        f"- Ollama generation model: `{config['generation_model']}` "
        f"(`{config['generation_model_digest']}`).",
        f"- Embedding model: `{config['embedding_model_id']}` "
        f"(`{config['embedding_model_digest']}`).",
        f"- Verified read-only evaluation schema: `{config['schema']}`.",
        f"- Dataset SHA-256: `{report['dataset_sha256']}`.",
        f"- Selected cases (limit {config['case_limit']}): "
        + ", ".join(record["id"] for record in report["cases"]) + ".",
        f"- Model calls: {sum(result['generation_attempts'] for result in summary['modes'].values())} "
        f"generation attempts; {report['query_embedding_attempts']} semantic query embedding attempts.",
        "",
        "## Measured results",
        "",
        f"Both modes accepted responses for {len(summary['paired_accepted_case_ids'])} "
        f"of {len(report['cases'])} matched questions. Latency and token medians use these paired accepted cases. "
        "Factual marker counts use paired accepted answerable questions.",
        "",
        "| Mode | Schema valid | Invalid | Unavailable | Accepted | Markers matched | "
        "Median total ms | Median input tokens | Median output tokens | Human review pending |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
    ]

    for mode, result in summary["modes"].items():
        markers = (
            f"{result['paired_markers_matched']}/{result['paired_markers_total']}"
            if result["paired_markers_total"] else "—"
        )
        lines.append(
            f"| {mode} | {result['structured_valid']} | {result['structured_invalid']} | "
            f"{result['structured_unavailable']} | {result['accepted_count']} | {markers} | "
            f"{format_value(result['paired_median_latency_ms'])} | "
            f"{format_value(result['paired_median_input_tokens'])} | "
            f"{format_value(result['paired_median_output_tokens'])} | {result['pending_review_count']} |"
        )

    lines.extend([
        "",
        "### Failures and deterministic gaps",
        ""
    ])
    for mode in MODES:
        failures = summary["modes"][mode]["failures"]
        lines.append(
            f"- {mode} failures: "
            + (", ".join(f"{case_id} ({error})" for case_id, error in failures.items()) or "none")
        )
        gaps = []
        for record in report["cases"]:
            result = record["modes"][mode]
            missing = [
                check["fact"] for check in result["factual_checks"]["checks"]
                if check["matched"] is False
            ]
            if missing:
                gaps.append(f"{record['id']} ({', '.join(missing)})")
            if (
                result["structured_output_valid"] is False
                and result["output_tokens"] == config["max_output_tokens"]
            ):
                lines.append(
                    f"- {record['id']} ({mode}) has invalid structured output and "
                    f"reported {config['max_output_tokens']} output tokens, the configured cap."
                )
        lines.append(f"- {mode} missing factual markers: " + (", ".join(gaps) or "none observed"))

    lines.extend([
        "",
        "## Human-review rubric",
        "",
        "Assign each applicable dimension a score of 0, 1 or 2. All unreviewed scores "
        "are pending with null values in the JSON. Faithfulness applies to the RAG mode, "
        "clarification to ambiguous cases, and abstention to unanswerable cases.",
        "",
        "| Dimension | 0 | 1 | 2 |",
        "|---|---|---|---|"
    ])
    for dimension, levels in RUBRIC.items():
        lines.append(f"| {dimension} | " + " | ".join(levels) + " |")

    lines.extend([
        "",
        "## Matched questions and responses",
        ""
    ])
    for record in report["cases"]:
        lines.extend([
            f"### {record['id']} — {record['category']}",
            "",
            record["question"],
            "",
            f"Expected {record['expected_behavior']}: {record['expected_response']}",
            ""
        ])
        if record["reference_evidence"]:
            lines.append("Reference passages:")
            for item in record["reference_evidence"]:
                lines.append(f"- `{item['source']}` — {item['passage'].replace(chr(10), ' ')}")
            lines.append("")

        for mode in MODES:
            result = record["modes"][mode]
            lines.extend([
                f"#### {mode}",
                "",
                f"Status: {result['status']}; schema validity: {result['structured_output_valid']}; "
                f"total latency: {result['total_latency_ms']:.2f} ms; "
                f"input/output tokens: {result['input_tokens']}/{result['output_tokens']}.",
                ""
            ])
            if result["error"]:
                lines.extend([f"Failure: `{result['error']}`.", ""])
            evidence = result["supplied_evidence"]
            if evidence is None:
                lines.append("Supplied evidence: unavailable.")
            elif not evidence:
                lines.append("Supplied evidence: none.")
            else:
                lines.append("Supplied evidence:")
            for item in evidence or []:
                lines.append(
                    f"- {item['source_id']} — `{item['source']}`, chunk {item['chunk_index']}, "
                    f"similarity {item['similarity']:.3f}: {item['excerpt'].replace(chr(10), ' ')}"
                )
            lines.append("")
            if result["raw_response"] is not None:
                lines.extend([
                    "```text",
                    json.dumps(result["parsed_response"], indent=2, ensure_ascii=False)
                    if result["parsed_response"] is not None else result["raw_response"],
                    "```",
                    ""
                ])
            checks = result["factual_checks"]
            if checks["status"] == "checked":
                lines.append(
                    "Factual markers: "
                    + ", ".join(
                        f"{check['fact']} ({'matched' if check['matched'] else 'missing'})"
                        for check in checks["checks"]
                    ) + "."
                )
            else:
                lines.append(f"Factual markers: {checks['status']}.")
            lines.extend([
                "Human review: " + ", ".join(
                    f"{dimension} {result['human_review']['scores'][dimension]['status'].replace('_', ' ')}"
                    for dimension in REVIEW_DIMENSIONS
                ) + ".",
                ""
            ])

    lines.extend([
        "## Method and limitations",
        "",
        "- Both modes use identical questions without history and the existing recommendation service, "
        "Ollama adapter, response schemas and bounded retry behavior.",
        "- Semantic RAG includes the normal evidence instructions and up to three chunks at cosine "
        "similarity ≥ 0.45. The snapshot was verified against the fixed corpus before generation.",
        "- The deterministic checks indicate presence of labelled text markers. They cannot "
        "establish meaning, correct attribution, negation or semantic completeness.",
        "- Reviewers should grade against the case reference and, for faithfulness, actual supplied "
        "passages. Citation identities are validated by the existing service.",
        "- Run order alternates modes per question. No separately controlled warm-up or repeated "
        "runs were used. End-to-end latency includes retrieval, model calls, retry time and validation.",
        "- This initial small balanced sample provides exploratory measurements. Semantic scores "
        "are explicitly pending human review.",
        ""
    ])
    return "\n".join(lines)


def run_comparison(password: str, model: str, limit: int, snapshot_path: Path) -> dict:
    dataset = load_dataset()
    cases = select_cases(dataset.cases, limit)
    model_provider = OllamaProvider(LOCAL_HOST, model)
    embedding_provider = OllamaEmbeddingProvider(LOCAL_HOST)
    installed = {
        item.model or item.name: item.digest
        for item in model_provider.client.list().models
    }
    generation_digest = installed.get(model)
    embedding_digest = installed.get(embedding_provider.model)
    if not generation_digest or not embedding_digest:
        raise ValueError("Both local Ollama models must be installed.")

    snapshot_bytes = snapshot_path.read_bytes()
    snapshot = json.loads(snapshot_bytes)
    repository, source_paths = open_corpus_snapshot(
        password, dataset, snapshot, embedding_provider.model_id, embedding_digest
    )
    loaded_before = [
        item.model or item.name for item in model_provider.client.ps().models
    ]
    run_at = datetime.now(timezone.utc).isoformat()
    records = compare_answers(cases, model_provider, embedding_provider, repository, source_paths)

    return {
        "run_at_utc": run_at,
        "configuration": {
            "generation_model": model,
            "generation_model_digest": generation_digest,
            "embedding_model_id": embedding_provider.model_id,
            "embedding_model_digest": embedding_digest,
            "schema": snapshot["configuration"]["schema"],
            "case_limit": limit,
            "case_selection": "round-robin categories in dataset order",
            "mode_order": "alternate first mode by case",
            "retrieval_strategy": "semantic",
            "evidence_chunk_k": 3,
            "min_similarity": 0.45,
            "generation_timeout_seconds": 120,
            "max_output_tokens": 1000,
            "thinking_enabled": False,
            "loaded_models_before": loaded_before
        },
        "dataset_sha256": sha256(DATASET_PATH.read_bytes()).hexdigest(),
        "corpus_snapshot_sha256": sha256(snapshot_bytes).hexdigest(),
        "corpus": snapshot["corpus"],
        "index_embedding_calls": 0,
        "query_embedding_attempts": sum(
            record["modes"]["semantic_rag"]["retrieval_latency_ms"] is not None
            for record in records
        ),
        "cases": records,
        "summary": summarize_answers(records),
        "human_rubric": RUBRIC
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare local answers with and without semantic RAG.")
    parser.add_argument("--limit", type=int, default=6)
    parser.add_argument("--model", default=os.getenv("OLLAMA_MODEL", "qwen3.5:4b"))
    parser.add_argument("--corpus-report", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.output.suffix != ".json":
        parser.error("--output must be a JSON path.")
    if not 1 <= args.limit <= len(load_dataset().cases):
        parser.error("--limit must be between 1 and the dataset size.")

    config = dotenv_values(Path(__file__).with_name(".env"))
    password = os.getenv("EVALUATION_POSTGRES_PASSWORD") or config.get("EVALUATION_POSTGRES_PASSWORD")
    if not password:
        parser.error("Set EVALUATION_POSTGRES_PASSWORD for the evaluation database.")

    try:
        report = run_comparison(password, args.model, args.limit, args.corpus_report)
    except (psycopg.Error, httpx.RequestError, ResponseError, ConnectionError, ValueError, OSError, KeyError) as exc:
        print(f"Evaluation setup failed: {type(exc).__name__}.")
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    args.output.with_suffix(".md").write_text(
        render_report(report, args.output.name), encoding="utf-8"
    )
    print(f"Reports saved to {args.output} and {args.output.with_suffix('.md')}")
    return int(any(mode["failures"] for mode in report["summary"]["modes"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
