import json
import re

from app.rag.service import InvalidCitationError, RAGContext
from app.schemas.recommendation import SourceCitation
from evaluation.dataset import EvaluationCase


SOURCE_MENTION = re.compile(r"\bS\d+\b")
ABSTENTION_CUE = re.compile(
    r"\b(?:cannot|can't|unable to|unavailable|unknown|insufficient (?:information|evidence)"
    r"|(?:do|does) not (?:explicitly\s+)?(?:have access|specify|state|name|mention|provide|know)"
    r"|not (?:explicitly\s+)?(?:specified|stated|provided|named|mentioned|available))\b",
    re.IGNORECASE
)
CLARIFICATION_CUE = re.compile(
    r"\b(?:clarify|clarification|please specify|please provide|do you mean)\b|\?",
    re.IGNORECASE
)


def rate(numerator: int, denominator: int) -> dict:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "value": numerator / denominator if denominator else None
    }


def _raw_object(raw_response: str | None) -> dict | None:
    if not raw_response:
        return None
    try:
        value = json.loads(raw_response)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _citation_field(raw_object: dict | None) -> tuple[str, list[str] | None]:
    if raw_object is None:
        return "unavailable", None
    if "citation_ids" not in raw_object:
        return "missing", None

    ids = raw_object["citation_ids"]
    if (
        not isinstance(ids, list)
        or len(ids) > 3
        or any(not isinstance(source_id, str) for source_id in ids)
    ):
        return "invalid", None
    return ("present" if ids else "empty"), ids


def _metadata_status(result: dict, ids: list[str] | None, evidence: dict | None) -> str:
    if result["status"] != "accepted":
        return "not_accepted"
    if ids is None or evidence is None:
        return "unavailable"

    context = RAGContext(
        prompt="",
        sources={
            source_id: SourceCitation.model_validate(item)
            for source_id, item in evidence.items()
        }
    )
    try:
        expected = [
            source.model_dump(mode="json")
            for source in context.resolve_citations(ids)
        ]
    except InvalidCitationError:
        return "mismatch"

    actual = (result["accepted_response"] or {}).get("citations")
    return "matches" if actual == expected else "mismatch"


def _passage_matches(
    case: EvaluationCase,
    evidence: dict | None,
    valid_ids: list[str] | None
) -> list[dict]:
    # Full reference-passage containment, allowing whitespace differences.
    matches = []
    for reference in case.evidence:
        supplied_ids = None
        if evidence is not None:
            supplied_ids = [
                source_id for source_id, item in evidence.items()
                if item["source"] == reference.source
                and " ".join(reference.passage.split()) in " ".join(item["excerpt"].split())
            ]

        cited_ids = None
        if supplied_ids is not None and valid_ids is not None:
            cited_ids = [source_id for source_id in supplied_ids if source_id in valid_ids]

        matches.append({
            "source": reference.source,
            "passage": reference.passage,
            "supplied_ids": supplied_ids,
            "cited_ids": cited_ids
        })
    return matches


def _passage_coverage(matches: list[dict], field: str) -> dict | None:
    if not matches or any(match[field] is None for match in matches):
        return None
    return rate(sum(bool(match[field]) for match in matches), len(matches))


def _response_text(result: dict) -> str | None:
    parsed = result["parsed_response"]
    if parsed is None:
        return None
    return f'{parsed["recommendation"]} {parsed["reasoning"]}'


def _semantic_review(case: EvaluationCase, with_rag: bool, result: dict) -> dict:
    parsed = result["parsed_response"]
    raw = result["raw_response"]
    status = "pending" if raw and raw.strip() else "unavailable"
    rag_status = status if with_rag else "not_applicable"

    # Sentence-sized review candidates are not identified factual claims.
    units = []
    if parsed is not None:
        units = [parsed["recommendation"]] + re.split(
            r"(?<=[.!?])\s+", parsed["reasoning"]
        )
    elif raw and raw.strip():
        units = [raw]

    return {
        "claim_support": {
            "status": rag_status,
            "supported_claim_count": None,
            "total_factual_claim_count": None,
            "rate": None
        },
        "claim_citation_coverage": {
            "status": rag_status,
            "cited_and_supported_claim_count": None,
            "total_factual_claim_count": None,
            "rate": None
        },
        "unsupported_claims": {"status": status, "count": None, "notes": None},
        "abstention": {
            "status": status if case.category == "unanswerable" else "not_applicable",
            "score": None
        },
        "clarification": {
            "status": status if case.category == "ambiguous" else "not_applicable",
            "score": None
        },
        "review_units": [
            {
                "id": f"U{index}",
                "text": text,
                "is_factual_claim": None,
                "support_status": rag_status,
                "supporting_citation_ids": None,
                "unsupported": None
            }
            for index, text in enumerate(units, start=1) if text.strip()
        ]
    }


def evaluate_response(case: EvaluationCase, mode: str, result: dict) -> dict:
    with_rag = mode == "semantic_rag"
    raw_object = _raw_object(result["raw_response"])
    source_items = result["supplied_evidence"]
    evidence = None
    if with_rag and source_items is not None:
        evidence = {item["source_id"]: item for item in source_items}
        if len(evidence) != len(source_items):
            raise ValueError("Duplicate source IDs in saved supplied evidence.")

    field_status, requested_ids = (
        _citation_field(raw_object) if with_rag else ("not_applicable", None)
    )
    unique_ids = list(dict.fromkeys(requested_ids)) if requested_ids is not None else None
    valid_ids = unknown_ids = cited_sources = None
    if unique_ids is not None and evidence is not None:
        valid_ids = [source_id for source_id in unique_ids if source_id in evidence]
        unknown_ids = [source_id for source_id in unique_ids if source_id not in evidence]
        cited_sources = list(dict.fromkeys(evidence[source_id]["source"] for source_id in valid_ids))

    relevant = set(case.relevant_sources)
    relevant_cited = off_label_cited = None
    if relevant and cited_sources is not None:
        relevant_cited = [source for source in cited_sources if source in relevant]
        off_label_cited = [source for source in cited_sources if source not in relevant]

    supplied_sources = None if evidence is None else {
        item["source"] for item in evidence.values()
    }
    relevant_supplied = (
        sorted(relevant & supplied_sources)
        if relevant and supplied_sources is not None else None
    )
    matches = _passage_matches(case, evidence, valid_ids)
    text = _response_text(result)
    prose_mentions = (
        list(dict.fromkeys(SOURCE_MENTION.findall(text))) if text is not None else None
    )
    unlisted_mentions = (
        [source_id for source_id in prose_mentions if source_id not in unique_ids]
        if prose_mentions is not None and unique_ids is not None else None
    )
    unknown_mentions = (
        [source_id for source_id in prose_mentions if source_id not in evidence]
        if prose_mentions is not None and evidence is not None else None
    )
    abstention_cues = (
        [match.group(0) for match in ABSTENTION_CUE.finditer(text)]
        if case.category == "unanswerable" and text is not None else None
    )
    clarification_cues = (
        [match.group(0) for match in CLARIFICATION_CUE.finditer(text)]
        if case.category == "ambiguous" and text is not None else None
    )
    metadata_status = (
        _metadata_status(result, requested_ids, evidence) if with_rag else "not_applicable"
    )

    flags = []
    if result["status"] == "failed":
        flags.append("response_failed")
    if result["structured_output_valid"] is False:
        flags.append("invalid_structured_output")
    if with_rag:
        if field_status in ("missing", "invalid"):
            flags.append(f"citation_field_{field_status}")
        if unknown_ids:
            flags.append("fabricated_citation_ids")
        if metadata_status == "mismatch":
            flags.append("accepted_citation_metadata_mismatch")
        if evidence == {}:
            flags.append("no_supplied_evidence")
        if relevant_supplied == [] and evidence:
            flags.append("no_labelled_document_supplied")
        if relevant_supplied and requested_ids == []:
            flags.append("empty_citations_with_labelled_evidence")
        if off_label_cited:
            flags.append("off_label_citations")
        if unlisted_mentions:
            flags.append("unlisted_prose_source_ids")
        if unknown_mentions:
            flags.append("unknown_prose_source_ids")
        if case.category == "unanswerable" and requested_ids:
            flags.append("unanswerable_with_citations")
    elif raw_object is not None and ("citation_ids" in raw_object or "citations" in raw_object):
        flags.append("unexpected_citations_without_rag")

    if abstention_cues == []:
        flags.append("abstention_cue_missing")
    if clarification_cues == []:
        flags.append("clarification_cue_missing")

    return {
        "mode": mode,
        "status": result["status"],
        "error": result["error"],
        "structured_output_valid": result["structured_output_valid"],
        "parsed_response": result["parsed_response"],
        "raw_response": result["raw_response"] if result["parsed_response"] is None else None,
        "supplied_evidence": source_items,
        "factual_checks": result["factual_checks"],
        "deterministic": {
            "citation_field_status": field_status,
            "requested_ids": requested_ids,
            "valid_ids": valid_ids,
            "unknown_ids": unknown_ids,
            "duplicate_id_count": (
                len(requested_ids) - len(unique_ids) if requested_ids is not None else None
            ),
            "identity_validity": (
                rate(len(valid_ids), len(unique_ids)) if valid_ids is not None else None
            ),
            "accepted_metadata_status": metadata_status,
            "cited_sources": cited_sources,
            "relevant_cited_sources": relevant_cited,
            "off_label_cited_sources": off_label_cited,
            "relevant_supplied_sources": relevant_supplied,
            "citation_document_precision": (
                rate(len(relevant_cited), len(cited_sources))
                if relevant_cited is not None else None
            ),
            "citation_document_coverage": (
                rate(len(relevant_cited), len(relevant)) if relevant_cited is not None else None
            ),
            "supplied_document_coverage": (
                rate(len(relevant_supplied), len(relevant))
                if relevant_supplied is not None else None
            ),
            "reference_passage_matches": matches,
            "supplied_reference_passage_coverage": _passage_coverage(matches, "supplied_ids"),
            "cited_reference_passage_coverage": _passage_coverage(matches, "cited_ids"),
            "prose_source_mentions": prose_mentions,
            "unlisted_prose_source_mentions": unlisted_mentions,
            "unknown_prose_source_mentions": unknown_mentions,
            "abstention_cues": abstention_cues,
            "clarification_cues": clarification_cues,
            "flags": flags
        },
        "semantic_review": _semantic_review(case, with_rag, result)
    }
