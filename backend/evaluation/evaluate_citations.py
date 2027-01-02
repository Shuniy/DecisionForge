import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from evaluation.answer_comparison import MODES
from evaluation.citation_checks import evaluate_response, rate
from evaluation.dataset import CORPUS_ROOT, DATASET_PATH, load_dataset


RESULTS = Path(__file__).with_name("results")
DEFAULT_INPUT = RESULTS / "answer-comparison.json"
DEFAULT_OUTPUT = RESULTS / "citation-evaluation.json"


def _aggregate_rates(results: list[dict], field: str) -> dict | None:
    metrics = [
        result["deterministic"][field] for result in results
        if result["deterministic"][field] is not None
    ]
    if not metrics:
        return None
    return rate(
        sum(metric["numerator"] for metric in metrics),
        sum(metric["denominator"] for metric in metrics)
    )


def _cue_summary(records: list[dict], mode: str, field: str) -> dict:
    eligible = [
        record for record in records
        if record["modes"][mode]["deterministic"][field] is not None
    ]
    with_cues = [
        record["id"] for record in eligible
        if record["modes"][mode]["deterministic"][field]
    ]
    return {
        "rate": rate(len(with_cues), len(eligible)),
        "case_ids_with_cues": with_cues
    }


def summarize_citations(records: list[dict]) -> dict:
    summary = {}
    for mode in MODES:
        results = [record["modes"][mode] for record in records]
        accepted = [result for result in results if result["status"] == "accepted"]
        flags = {}
        for record in records:
            for flag in record["modes"][mode]["deterministic"]["flags"]:
                flags.setdefault(flag, []).append(record["id"])

        semantic_statuses = {
            field: dict(Counter(
                result["semantic_review"][field]["status"] for result in results
            ))
            for field in (
                "claim_support", "claim_citation_coverage", "unsupported_claims",
                "abstention", "clarification"
            )
        }

        summary[mode] = {
            "cases": len(results),
            "accepted": len(accepted),
            "citation_field_statuses": dict(Counter(
                result["deterministic"]["citation_field_status"] for result in results
            )),
            "accepted_metadata_statuses": dict(Counter(
                result["deterministic"]["accepted_metadata_status"] for result in accepted
            )),
            "identity_validity": _aggregate_rates(results, "identity_validity"),
            "citation_document_precision": _aggregate_rates(accepted, "citation_document_precision"),
            "citation_document_coverage": _aggregate_rates(accepted, "citation_document_coverage"),
            "supplied_document_coverage": _aggregate_rates(accepted, "supplied_document_coverage"),
            "supplied_reference_passage_coverage": _aggregate_rates(
                accepted, "supplied_reference_passage_coverage"
            ),
            "cited_reference_passage_coverage": _aggregate_rates(
                accepted, "cited_reference_passage_coverage"
            ),
            "cases_without_relevance": [
                record["id"] for record in records if not record["relevant_sources"]
            ],
            "unanswerable_with_supplied_evidence": [
                record["id"] for record in records
                if record["category"] == "unanswerable"
                and record["modes"][mode]["supplied_evidence"]
            ],
            "unanswerable_with_citations": flags.get("unanswerable_with_citations", []),
            "abstention_cues": _cue_summary(records, mode, "abstention_cues"),
            "clarification_cues": _cue_summary(records, mode, "clarification_cues"),
            "flags": flags,
            "semantic_review_statuses": semantic_statuses,
            "semantic_scores": {
                "claim_support_rate": None,
                "claim_citation_coverage": None,
                "unsupported_claim_count": None,
                "abstention_score": None,
                "clarification_score": None
            }
        }
    return summary


def evaluate_saved_answers(path: Path) -> dict:
    dataset = load_dataset()
    saved_bytes = path.read_bytes()
    saved = json.loads(saved_bytes)
    dataset_hash = sha256(DATASET_PATH.read_bytes()).hexdigest()
    if saved["dataset_sha256"] != dataset_hash:
        raise ValueError("Saved answer results do not match the evaluation dataset.")
    if (
        [entry["source"] for entry in saved["corpus"]] != dataset.corpus
        or any(
            entry["sha256"] != sha256((CORPUS_ROOT / entry["source"]).read_bytes()).hexdigest()
            for entry in saved["corpus"]
        )
    ):
        raise ValueError("Saved answer results do not match the evaluation corpus.")

    cases = {case.id: case for case in dataset.cases}
    source_paths = {entry["document_id"]: entry["source"] for entry in saved["corpus"]}
    seen = set()
    records = []
    for record in saved["cases"]:
        case = cases[record["id"]]
        if (
            case.id in seen
            or record["question"] != case.question
            or record["category"] != case.category
            or record["expected_response"] != case.expected_response
            or record["expected_behavior"] != case.expected_behavior
            or record["reference_evidence"] != [item.model_dump() for item in case.evidence]
            or set(record["modes"]) != set(MODES)
        ):
            raise ValueError(f"Saved case {case.id} does not match the evaluation labels or modes.")
        if any(
            source_paths.get(item["document_id"]) != item["source"]
            for result in record["modes"].values()
            for item in result["supplied_evidence"] or []
        ):
            raise ValueError(f"Saved evidence for {case.id} does not match the corpus source map.")

        seen.add(case.id)
        records.append({
            "id": case.id,
            "question": case.question,
            "category": case.category,
            "expected_behavior": case.expected_behavior,
            "expected_response": case.expected_response,
            "relevant_sources": case.relevant_sources,
            "modes": {
                mode: evaluate_response(case, mode, record["modes"][mode])
                for mode in MODES
            }
        })
    if not records:
        raise ValueError("The saved answer report contains no cases.")

    return {
        "source_report_sha256": sha256(saved_bytes).hexdigest(),
        "source_run_at_utc": saved["run_at_utc"],
        "dataset_sha256": dataset_hash,
        "configuration": saved["configuration"],
        "cases": records,
        "summary": summarize_citations(records)
    }


def format_rate(metric: dict | None) -> str:
    if metric is None or metric["value"] is None:
        return "—"
    return f"{metric['numerator']}/{metric['denominator']} ({metric['value']:.3f})"


def _ids(values: list[str] | None) -> str:
    if values is None:
        return "—"
    return ", ".join(values) if values else "none"


def render_report(report: dict, data_filename: str) -> str:
    summary = report["summary"]
    lines = [
        "# Phase 5.5 — Citation and claim evaluation",
        "",
        f"Offline evaluation of the Phase 5.4 run recorded at {report['source_run_at_utc']}. "
        f"[Full evaluation records]({data_filename})",
        "",
        f"- Source answer report SHA-256: `{report['source_report_sha256']}`.",
        f"- Dataset SHA-256: `{report['dataset_sha256']}`.",
        f"- Model: `{report['configuration']['generation_model']}`.",
        f"- {len(report['cases'])} matched questions, two saved modes per question.",
        "",
        "## Deterministic metrics",
        "",
        "Fractions show counted items and denominators. Citation identity uses distinct requested "
        "IDs across inspectable attempts, including rejected responses. Document and passage "
        "metrics aggregate accepted RAG responses with relevance labels. Documents are deduplicated "
        "per question. A dash denotes an unavailable or undefined metric.",
        "",
        "| Mode | Accepted | ID validity | Labelled citation precision | Labelled document coverage | Supplied document coverage | Supplied passage coverage | Cited passage coverage |",
        "|---|---:|---|---|---|---|---|---|"
    ]
    fields = (
        "identity_validity", "citation_document_precision", "citation_document_coverage",
        "supplied_document_coverage", "supplied_reference_passage_coverage",
        "cited_reference_passage_coverage"
    )
    for mode, row in summary.items():
        lines.append(
            f"| {mode} | {row['accepted']}/{row['cases']} | "
            + " | ".join(format_rate(row[field]) for field in fields) + " |"
        )

    lines.extend([
        "",
        "- ID validity = valid distinct IDs / distinct requested IDs in the current evidence.",
        "- Labelled citation precision = distinct validly cited documents with a relevance "
        "label / distinct validly cited documents; labelled coverage uses all labelled documents "
        "as its denominator.",
        "- Passage coverage = complete labelled reference passages found in an individual supplied "
        "or cited excerpt from the same source / all labelled reference passages. Whitespace is "
        "normalized. Presence of a passage does not establish support for an answer's claims.",
        "- Empty citation lists give zero coverage on labelled cases; precision and ID validity "
        "have no denominator. No-RAG and unanswerable cases have undefined label-based metrics.",
        "",
        "## Observable abstention and clarification cues",
        "",
        "Lexical cues are measured on schema-valid text for the corresponding categories. "
        "They indicate wording only; the semantic adequacy of abstention and clarification is pending.",
        "",
        "| Mode | Unanswerable cases | With supplied evidence | With citation IDs | Abstention cues | Clarification cues |",
        "|---|---|---|---|---|---|"
    ])
    for mode, row in summary.items():
        lines.append(
            f"| {mode} | {_ids(row['cases_without_relevance'])} | "
            f"{_ids(row['unanswerable_with_supplied_evidence'])} | "
            f"{_ids(row['unanswerable_with_citations'])} | "
            f"{format_rate(row['abstention_cues']['rate'])} | "
            f"{format_rate(row['clarification_cues']['rate'])} |"
        )

    lines.extend([
        "",
        "## Per-case diagnostics",
        "",
        "| Case | Mode | Citation field | Valid IDs | Unknown IDs | Metadata | Doc coverage | Cited passage coverage | Diagnostic flags |",
        "|---|---|---|---|---|---|---|---|---|"
    ])
    for record in report["cases"]:
        for mode in MODES:
            result = record["modes"][mode]["deterministic"]
            lines.append(
                f"| {record['id']} | {mode} | {result['citation_field_status']} | "
                f"{_ids(result['valid_ids'])} | {_ids(result['unknown_ids'])} | "
                f"{result['accepted_metadata_status']} | "
                f"{format_rate(result['citation_document_coverage'])} | "
                f"{format_rate(result['cited_reference_passage_coverage'])} | "
                f"{_ids(result['flags'])} |"
            )

    lines.extend(["", "### Observations", ""])
    for mode, row in summary.items():
        lines.append(
            f"- {mode} citation fields: "
            + ", ".join(f"{key} {count}" for key, count in row["citation_field_statuses"].items())
            + "."
        )
        if mode == "semantic_rag":
            lines.append(
                "- Accepted citation metadata: "
                + ", ".join(f"{key} {count}" for key, count in row["accepted_metadata_statuses"].items())
                + "."
            )
        for flag, case_ids in row["flags"].items():
            lines.append(f"- {mode}, {flag}: {_ids(case_ids)}.")
    for record in report["cases"]:
        for mode in MODES:
            result = record["modes"][mode]["deterministic"]
            if result["unlisted_prose_source_mentions"]:
                lines.append(
                    f"- {record['id']} ({mode}) mentions "
                    f"{_ids(result['unlisted_prose_source_mentions'])} in prose outside the requested citation list."
                )

    lines.extend([
        "",
        "## Semantic review worksheet",
        "",
        "All unreviewed claim support, claim citation coverage, unsupported-claim counts, "
        "abstention and clarification judgments remain pending or explicitly not applicable/unavailable. "
        "Review units in the JSON are sentence-sized candidates for manual inspection, "
        "and may contain multiple claims or non-factual language. The JSON includes the saved "
        "response text, reference passages and exact supplied excerpts.",
        "",
        "| Case | Mode | Claim support | Claim citation coverage | Unsupported claims | Abstention | Clarification | Review units |",
        "|---|---|---|---|---|---|---|---:|"
    ])
    review_fields = (
        "claim_support", "claim_citation_coverage", "unsupported_claims", "abstention", "clarification"
    )
    for record in report["cases"]:
        for mode in MODES:
            review = record["modes"][mode]["semantic_review"]
            statuses = " | ".join(review[field]["status"] for field in review_fields)
            lines.append(
                f"| {record['id']} | {mode} | {statuses} | {len(review['review_units'])} |"
            )

    lines.extend([
        "",
        "### Review method",
        "",
        "1. Split each candidate review unit into its factual claims; skip explicitly marked "
        "opinions, recommendations and hypotheses that make no factual assertion.",
        "2. Check each RAG claim against supplied passages and the actual cited IDs. Record "
        "supported, partially supported or unsupported and note the supporting passage IDs. "
        "Claim support rate uses fully supported claims divided by factual claims requiring "
        "evidence; claim citation coverage uses claims with a supporting citation divided by "
        "the same denominator.",
        "3. Record unsupported or contradicted corpus-specific assertions and their reasons. "
        "For no-RAG responses, inspect the corpus and case references for requested facts. "
        "A document label or lexical match alone cannot settle whether the assertion is supported.",
        "4. Apply the Phase 5.4 clarification/abstention rubric (0–2). For unanswerable questions, "
        "check that the missing requested fact is acknowledged and that the required information "
        "is requested; for ambiguous questions, check that the relevant distinction is elicited.",
        "",
        "## Scope and limitations",
        "",
        "- This report only uses saved responses and corpus labels. No model, embedding or database calls were made.",
        "- Diagnostic flags highlight review candidates; an empty citation list can be appropriate "
        "for a clarification or abstention, and citations on unanswerable cases can refer to context.",
        "- Mocked regressions cover fabricated and missing citations, irrelevant or insufficient "
        "evidence, ambiguous questions and document-based prompt injection. Injection tests verify "
        "prompt boundaries and unknown-ID rejection with controlled model output. Live model "
        "resistance to document instructions has not been tested.",
        "- The six-case baseline cannot establish general hallucination or abstention rates. "
        "Semantic scores are unreviewed.",
        ""
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate saved citation and answer records offline.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.output.suffix != ".json":
        parser.error("--output must be a JSON path.")
    if args.input.resolve() == args.output.resolve():
        parser.error("Choose a separate path for the evaluation output.")

    report = evaluate_saved_answers(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    args.output.with_suffix(".md").write_text(
        render_report(report, args.output.name), encoding="utf-8"
    )
    print(f"Reports saved to {args.output} and {args.output.with_suffix('.md')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
