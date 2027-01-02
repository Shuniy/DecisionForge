import re

from app.schemas.recommendation import RecommendationResponse
from evaluation.dataset import EvaluationCase


# Corpus-grounded text markers for answerable questions. These are presence
# checks, not semantic judgements. Equivalent wording can miss a marker.
FACT_MARKERS = {
    "eval-01": {
        "PostgreSQL": r"\bpostgres(?:ql)?\b"
    },
    "eval-02": {
        "modular monolith": r"\bmodular[\s-]+monolith\b",
        "PostgreSQL 17": r"\bpostgres(?:ql)?\s+(?:v(?:ersion)?\s*)?17\b"
    },
    "eval-03": {
        "12 minutes": r"\b(?:12|twelve)[\s-]+(?:minutes?|mins?)\b",
        "8 units": r"\b(?:8|eight)[\s-]+(?:units?|items?)\b",
        "single SKU": r"\b(?:single|one|1|same)[\s-]+sku\b"
    },
    "eval-04": {
        "one successful reservation": r"\b(?:only one|one succeeds|one successful|one wins|single successful)\b",
        "transaction": r"\b(?:same|single|one|atomic)\s+(?:database\s+)?transaction\b",
        "row-level locking": r"\b(?:row[\s-]+level lock(?:s|ing)?|select\s+for\s+update)\b"
    },
    "eval-05": {
        "POST /v1/reservations": r"\bpost\s+/v1/reservations\b(?!/)",
        "sku": r"\bsku\b",
        "quantity": r"\bquantity\b",
        "Idempotency-Key": r"\bidempotency[\s-]+key\b",
        "HTTP 201": r"\b201\b",
        "reservation_id": r"\breservation_id\b",
        "status": r"\bstatus\b",
        "expires_at": r"\bexpires_at\b"
    },
    "eval-06": {
        "original response": r"\b(?:original|same|previous)\s+response\b",
        "HTTP 409": r"\b409\b",
        "24 hours": r"\b(?:24|twenty[\s-]+four)[\s-]+(?:hours?|hrs?)\b"
    },
    "eval-07": {
        "release reserved inventory": r"\b(?:releases?|released|releasing|returns?|restores?)\b",
        "expired reservation": r"\bexpired\b",
        "confirmation failure": r"\b(?:fails?|failed|rejected?|rejects|cannot\s+confirm)\b"
    },
    "eval-08": {
        "transactional outbox": r"\boutbox\b",
        "5 seconds": r"\b(?:5|five)[\s-]+(?:seconds?|secs?)\b",
        "event ID": r"\bevent[\s_-]+id\b",
        "deduplication": r"\b(?:deduplicat\w*|duplicate\w*|idempoten\w*)\b"
    },
    "eval-09": {
        "RPO": r"\b(?:rpo|recovery point objective)\b",
        "5 minutes": r"\b(?:5|five)[\s-]+(?:minutes?|mins?)\b",
        "RTO": r"\b(?:rto|recovery time objective)\b",
        "30 minutes": r"\b(?:30|thirty)[\s-]+(?:minutes?|mins?)\b",
        "p95": r"\b(?:p95|95th percentile)\b",
        "250 milliseconds": r"\b250[\s-]*(?:milliseconds?|ms)\b"
    }
}


def check_facts(
    case: EvaluationCase,
    response: RecommendationResponse | None
) -> dict:
    if case.category != "answerable":
        return {"status": "not_applicable", "matched_count": None, "checks": []}

    markers = FACT_MARKERS[case.id]
    if response is None:
        return {
            "status": "unavailable",
            "matched_count": None,
            "checks": [{"fact": fact, "matched": None} for fact in markers]
        }

    text = f"{response.recommendation} {response.reasoning}"
    text = text.replace("`", "").replace("*", "")
    text = " ".join(text.split())
    checks = [
        {"fact": fact, "matched": bool(re.search(pattern, text, re.IGNORECASE))}
        for fact, pattern in markers.items()
    ]
    return {
        "status": "checked",
        "matched_count": sum(check["matched"] for check in checks),
        "checks": checks
    }


REVIEW_DIMENSIONS = (
    "correctness", "faithfulness", "completeness", "clarification", "abstention"
)


def pending_review(case: EvaluationCase, with_rag: bool, has_response: bool) -> dict:
    applicable = {
        "correctness": True,
        "faithfulness": with_rag,
        "completeness": True,
        "clarification": case.category == "ambiguous",
        "abstention": case.category == "unanswerable"
    }
    status = "pending" if has_response else "unavailable"

    return {
        "status": status,
        "scores": {
            dimension: {
                "status": status if applicable[dimension] else "not_applicable",
                "score": None
            }
            for dimension in REVIEW_DIMENSIONS
        },
        "notes": None
    }
