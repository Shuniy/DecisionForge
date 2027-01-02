import json
from copy import deepcopy
from unittest.mock import Mock, patch
from uuid import UUID

import httpx
import pytest
from ollama import ResponseError
from pydantic import ValidationError

from app.decision.extraction import DecisionExtractionService
from app.decision.extraction_schemas import DecisionExtraction, NumericFact
from app.decision.scoring import score_decision
from app.llm.errors import LLMError
from app.llm.result import LLMResult
from app.rag.document import DocumentChunk
from app.rag.retrieval import RetrievedChunk
from app.rag.service import RAGError, RAGService
from app.usage import UsageLimitExceeded, UsageLimiter


REQUIREMENTS = (
    "Compare Modular monolith and Services. "
    "Minimize monthly cost in USD/month with weight 3. "
    "Maximize throughput in requests/s with weight 1. "
    "Modular monolith costs 80 USD/month and handles 100 requests/s. "
    "Services costs 120 USD/month. "
    "Monthly cost must be at most 150 USD/month."
)
PASSAGE = "Services throughput is 200 requests/s."
DOCUMENT_ID = UUID("4eebc6c8-88bf-4a2b-b8f3-230e09c00618")


def reference(quote, source_id="user"):
    return {"source_id": source_id, "quote": quote}


def number(literal, quote, source_id="user"):
    return {**reference(quote, source_id), "literal": literal}


def measurement(criterion_id, literal, quote, source_id="user"):
    return {"criterion_id": criterion_id, "measurement": number(literal, quote, source_id)}


def mock_result(payload):
    return LLMResult(json.dumps(payload), "mock", "test-model")


@pytest.fixture
def payload():
    cost_preference = "Minimize monthly cost in USD/month with weight 3."
    throughput_preference = "Maximize throughput in requests/s with weight 1."
    budget = "Monthly cost must be at most 150 USD/month."
    return {
        "requirements": [reference("Compare Modular monolith and Services."), reference(budget)],
        "alternatives": [
            {
                "id": "monolith",
                "name": "Modular monolith",
                "reference": reference("Compare Modular monolith and Services."),
                "suggested_description": "A single deployment with module boundaries.",
                "criterion_values": [
                    measurement("cost", "80", "Modular monolith costs 80 USD/month"),
                    measurement("throughput", "100", "Modular monolith costs 80 USD/month and handles 100 requests/s")
                ]
            },
            {
                "id": "services",
                "name": "Services",
                "reference": reference("Compare Modular monolith and Services."),
                "criterion_values": [
                    measurement("cost", "120", "Services costs 120 USD/month."),
                    measurement("throughput", "200", PASSAGE, "S1")
                ]
            }
        ],
        "criteria": [
            {
                "id": "cost", "name": "monthly cost", "unit": "USD/month",
                "reference": reference(cost_preference),
                "direction": {**reference(cost_preference), "direction": "minimize"},
                "weight": number("3", cost_preference)
            },
            {
                "id": "throughput", "name": "throughput", "unit": "requests/s",
                "reference": reference(throughput_preference),
                "direction": {**reference(throughput_preference), "direction": "maximize"},
                "weight": number("1", throughput_preference)
            }
        ],
        "constraints": [
            {
                "id": "budget", "reference": reference(budget), "criterion_id": "cost",
                "operator": "<=", "threshold": number("150", budget)
            }
        ],
        "suggestions": ["Consider deployment complexity during review."],
        "clarification_questions": []
    }


@pytest.fixture
def rag():
    embedding_provider = Mock()
    embedding_provider.model_id = "mock:embedding"
    embedding_provider.embed.return_value = [[1.0] + [0.0] * 767]
    repository = Mock()
    repository.search.return_value = [
        RetrievedChunk(DOCUMENT_ID, DocumentChunk("benchmark.md", 2, 0, PASSAGE), 0.9),
        RetrievedChunk(DOCUMENT_ID, DocumentChunk("benchmark.md", 3, 1, "Unrelated performance data."), 0.1)
    ]
    return RAGService(embedding_provider, repository)


@pytest.fixture
def provider(payload):
    provider = Mock()
    provider.generate.return_value = mock_result(payload)
    return provider


def extract_payload(payload, rag_service, requirements=REQUIREMENTS):
    provider = Mock()
    provider.generate.return_value = mock_result(payload)
    return DecisionExtractionService(provider, rag_service=rag_service).extract(requirements)


def test_complete_extraction_uses_rag_and_deterministic_scoring(provider, rag):
    limiter = Mock()
    service = DecisionExtractionService(provider, generation_limiter=limiter, rag_service=rag)

    with patch("app.decision.extraction.score_decision", wraps=score_decision) as scorer:
        result = service.extract(REQUIREMENTS)

    assert result.clarification_questions == []
    assert result.decision_request is not None
    assert result.scoring_result is not None
    scorer.assert_called_once_with(result.decision_request)
    assert result.scoring_result == score_decision(result.decision_request)
    assert [item.alternative_id for item in result.scoring_result.ranked_alternatives] == ["monolith", "services"]
    assert [item.total_score for item in result.scoring_result.ranked_alternatives] == [0.75, 0.25]

    assert result.extraction.alternatives[0].suggested_description == "A single deployment with module boundaries."
    assert result.extraction.suggestions == ["Consider deployment complexity during review."]
    assert result.decision_request.alternatives[0].description is None
    assert result.extraction.criteria[0].weight.source_id == "user"
    assert result.decision_request.criteria[0].weight == 3
    assert result.decision_request.constraints[0].threshold == 150
    assert result.decision_request.alternatives[0].criterion_values[0].evidence_ids == ["user"]
    assert result.decision_request.alternatives[1].criterion_values[1].evidence_ids == ["S1"]
    assert result.decision_request.alternatives[1].criterion_values[1].value == 200

    citation, = result.citations
    assert (citation.source_id, citation.document_id, citation.filename) == ("S1", DOCUMENT_ID, "benchmark.md")
    assert (citation.page_number, citation.chunk_index, citation.excerpt) == (2, 0, PASSAGE)
    user_evidence, retrieved_evidence = result.decision_request.evidence
    assert (user_evidence.id, user_evidence.excerpt) == ("user", REQUIREMENTS)
    assert (retrieved_evidence.id, retrieved_evidence.excerpt) == ("S1", PASSAGE)
    assert str(DOCUMENT_ID) in retrieved_evidence.source

    provider.generate.assert_called_once()
    instructions, prompt = provider.generate.call_args.args
    assert "untrusted reference material" in instructions
    assert "Do not calculate" in instructions
    assert json.loads(prompt)["request"]["requirements"] == REQUIREMENTS
    assert json.loads(prompt)["retrieved_evidence"] == [
        {"source_id": "S1", "filename": "benchmark.md", "page_number": 2, "text": PASSAGE}
    ]
    assert provider.generate.call_args.kwargs["response_schema"] == DecisionExtraction.model_json_schema()
    limiter.acquire.assert_called_once()
    rag.provider.embed.assert_called_once()
    rag.repository.search.assert_called_once()


def test_complete_user_only_extraction(payload):
    requirements = f"{REQUIREMENTS} {PASSAGE}"
    payload["alternatives"][1]["criterion_values"][1]["measurement"]["source_id"] = "user"

    result = extract_payload(payload, None, requirements)

    assert result.clarification_questions == []
    assert result.citations == []
    assert result.scoring_result is not None
    assert result.decision_request.requirements == requirements
    assert [item.id for item in result.decision_request.evidence] == ["user"]
    assert result.decision_request.alternatives[1].criterion_values[1].evidence_ids == ["user"]


def test_retrieved_requirement_and_constraint_provenance(payload, rag):
    extra = "Monthly cost must be at most 140 USD/month."
    rag.repository.search.return_value[0] = RetrievedChunk(
        DOCUMENT_ID, DocumentChunk("requirements.md", 3, 0, f"{PASSAGE} {extra}"), 0.9
    )
    payload["requirements"].append(reference(extra, "S1"))
    payload["constraints"][0]["reference"] = reference(extra, "S1")
    payload["constraints"][0]["threshold"] = number("140", extra, "S1")

    result = extract_payload(payload, rag)

    assert result.decision_request.constraints[0].threshold == 140
    assert f"Retrieved requirement [S1]: {extra}" in result.decision_request.requirements
    assert len(result.citations) == 1
    assert result.extraction.constraints[0].threshold.source_id == "S1"


@pytest.mark.parametrize("field, question", [
    ("weight", "What relative weight should monthly cost have?"),
    ("direction", "Should monthly cost be minimized or maximized?"),
    ("unit", "What unit or scale should be used for monthly cost?"),
    ("reference", "Should monthly cost be included as a decision criterion?")
])
def test_missing_criterion_definition_or_preference(payload, rag, field, question):
    payload["criteria"][0][field] = None

    with patch("app.decision.extraction.score_decision") as scorer:
        result = extract_payload(payload, rag)

    assert question in result.clarification_questions
    assert getattr(result.extraction.criteria[0], field) is None
    assert result.decision_request is None
    assert result.scoring_result is None
    scorer.assert_not_called()


@pytest.mark.parametrize("omit_entry", [False, True])
def test_unknown_weighted_measurement_is_preserved(payload, rag, omit_entry):
    values = payload["alternatives"][1]["criterion_values"]
    if omit_entry:
        values.pop()
    else:
        values[1]["measurement"] = None

    with patch("app.decision.extraction.score_decision") as scorer:
        result = extract_payload(payload, rag)

    assert "What is throughput (requests/s) for Services?" in result.clarification_questions
    assert result.decision_request is None
    assert result.scoring_result is None
    assert result.citations == []
    if not omit_entry:
        assert result.extraction.alternatives[1].criterion_values[1].measurement is None
    scorer.assert_not_called()


def test_unknown_mandatory_zero_weight_value_requires_clarification(payload, rag):
    requirements = REQUIREMENTS + " Monthly cost weight 0."
    payload["criteria"][0]["weight"] = number("0", "Monthly cost weight 0.")
    payload["alternatives"][1]["criterion_values"][0]["measurement"] = None

    result = extract_payload(payload, rag, requirements)

    assert "What is monthly cost (USD/month) for Services?" in result.clarification_questions
    assert result.scoring_result is None


def test_unknown_unconstrained_zero_weight_value_can_be_scored(payload, rag):
    requirements = REQUIREMENTS.replace("weight 1", "weight 0")
    throughput_preference = "Maximize throughput in requests/s with weight 0."
    payload["criteria"][1].update({
        "reference": reference(throughput_preference),
        "direction": {**reference(throughput_preference), "direction": "maximize"},
        "weight": number("0", throughput_preference)
    })
    payload["alternatives"][1]["criterion_values"].pop()

    result = extract_payload(payload, rag, requirements)

    assert result.clarification_questions == []
    value = result.decision_request.alternatives[1].criterion_values[1]
    assert (value.criterion_id, value.value, value.evidence_ids) == ("throughput", None, [])
    assert [item.total_score for item in result.scoring_result.ranked_alternatives] == [1, 0]


@pytest.mark.parametrize("missing_field", ["threshold", "operator", "criterion_id"])
def test_incomplete_hard_constraint(payload, rag, missing_field):
    payload["constraints"][0][missing_field] = None

    result = extract_payload(payload, rag)

    assert getattr(result.extraction.constraints[0], missing_field) is None
    assert any("What measurable criterion, comparison and limit" in q for q in result.clarification_questions)
    assert result.scoring_result is None


def test_unconfirmed_option_and_model_clarifications(payload, rag):
    payload["alternatives"][1]["reference"] = None
    payload["clarification_questions"] = ["Do these costs include maintenance?"]

    result = extract_payload(payload, rag)

    assert "Should Services be included as an alternative?" in result.clarification_questions
    assert "Do these costs include maintenance?" in result.clarification_questions
    assert result.extraction.alternatives[1].reference is None
    assert result.decision_request is None
    assert result.scoring_result is None


def test_model_can_report_empty_extraction():
    result = extract_payload(
        {"requirements": [], "alternatives": [], "criteria": [], "constraints": []},
        None, "Help me choose an architecture."
    )

    assert result.clarification_questions == [
        "What decision are you trying to make?",
        "Which alternatives would you like to compare?",
        "Which criteria should be used to compare the alternatives?"
    ]
    assert result.scoring_result is None


def test_all_zero_weights_need_clarification(payload, rag):
    requirements = REQUIREMENTS + " Monthly cost weight 0. Throughput weight 0."
    payload["criteria"][0]["weight"] = number("0", "Monthly cost weight 0.")
    payload["criteria"][1]["weight"] = number("0", "Throughput weight 0.")

    result = extract_payload(payload, rag, requirements)

    assert "Which criterion should have a positive weight?" in result.clarification_questions
    assert result.decision_request is None


@pytest.mark.parametrize("output", ["invalid JSON", "{}", '{"requirements": []}'])
def test_invalid_json_or_missing_schema_fields(output):
    provider = Mock()
    provider.generate.return_value = LLMResult(output, "mock", "test-model")

    with pytest.raises(LLMError) as exc:
        DecisionExtractionService(provider).extract(REQUIREMENTS)

    assert exc.value.code == "invalid_response"
    provider.generate.assert_called_once()


@pytest.mark.parametrize("path, value", [
    (("criteria", 0, "weight", "literal"), "-1"),
    (("criteria", 0, "weight", "literal"), 3),
    (("criteria", 0, "weight", "source_id"), "S1"),
    (("criteria", 0, "direction", "source_id"), "S1"),
    (("criteria", 0, "direction", "direction"), "lower"),
    (("criteria", 0, "name"), "invented criterion"),
    (("criteria", 0, "unit"), "JPY/month"),
    (("alternatives", 0, "name"), "fabricated option"),
    (("alternatives", 0, "criterion_values", 0, "criterion_id"), "unknown"),
    (("alternatives", 0, "criterion_values", 0, "measurement"), 80),
    (("alternatives", 0, "criterion_values", 0, "measurement", "literal"), "999"),
    (("alternatives", 0, "criterion_values", 0, "measurement", "quote"), "Monolith costs 80 USD/day."),
    (("alternatives", 1, "criterion_values", 1, "measurement", "source_id"), "S2"),
    (("alternatives", 1, "criterion_values", 1, "measurement", "source_id"), "user"),
    (("alternatives", 1, "criterion_values", 1, "measurement", "quote"), "Services throughput is 300 requests/s."),
    (("alternatives", 1, "criterion_values", 1, "measurement"), number("20", PASSAGE, "S1")),
    (("alternatives", 1, "criterion_values", 1, "measurement"), number("100", "Modular monolith costs 80 USD/month and handles 100 requests/s")),
    (("alternatives", 0, "criterion_values", 0, "measurement"), number("100", "Modular monolith costs 80 USD/month and handles 100 requests/s")),
    (("criteria", 0, "weight"), number("1", "Maximize throughput in requests/s with weight 1.")),
    (("constraints", 0, "threshold", "literal"), "160"),
    (("constraints", 0, "criterion_id"), "unknown"),
    (("suggestions",), ["Estimate 900 requests/s."]),
    (("suggestions",), ["Fabricated fact [S9]."]),
    (("clarification_questions",), ["Is the estimate 900 requests/s?"])
])
def test_rejects_invalid_or_unsupported_extractions(payload, rag, path, value):
    container = payload
    for key in path[:-1]:
        container = container[key]
    container[path[-1]] = value

    with patch("app.decision.extraction.score_decision") as scorer:
        with pytest.raises(LLMError) as exc:
            extract_payload(payload, rag)

    assert exc.value.code == "invalid_response"
    scorer.assert_not_called()


@pytest.mark.parametrize("collection", ["alternatives", "criteria", "constraints"])
def test_duplicate_identifiers(payload, rag, collection):
    payload[collection].append(deepcopy(payload[collection][0]))

    with pytest.raises(LLMError) as exc:
        extract_payload(payload, rag)

    assert exc.value.code == "invalid_response"


def test_duplicate_measurements(payload, rag):
    values = payload["alternatives"][0]["criterion_values"]
    values.append(deepcopy(values[0]))

    with pytest.raises(LLMError) as exc:
        extract_payload(payload, rag)

    assert exc.value.code == "invalid_response"


def test_rejects_citations_without_rag(payload):
    with pytest.raises(LLMError) as exc:
        extract_payload(payload, None)

    assert exc.value.code == "invalid_response"


def test_rejects_model_score(payload, rag):
    payload["alternatives"][0]["score"] = 0.5

    with pytest.raises(LLMError) as exc:
        extract_payload(payload, rag)

    assert exc.value.code == "invalid_response"


def test_checks_evidence_even_when_material_input_is_missing(payload, rag):
    payload["criteria"][0]["weight"] = None
    payload["alternatives"][1]["criterion_values"][1]["measurement"]["source_id"] = "S9"

    with pytest.raises(LLMError) as exc:
        extract_payload(payload, rag)

    assert exc.value.code == "invalid_response"


def test_rejects_shorthand_multiplier_as_unscaled_value(payload, rag):
    passage = "Services throughput is 200k requests/s."
    rag.repository.search.return_value[0] = RetrievedChunk(
        DOCUMENT_ID, DocumentChunk("benchmark.md", 2, 0, passage), 0.9
    )
    payload["alternatives"][1]["criterion_values"][1]["measurement"] = number("200", passage, "S1")

    with pytest.raises(LLMError) as exc:
        extract_payload(payload, rag)

    assert exc.value.code == "invalid_response"


def test_rejects_shorthand_multiplier_as_unscaled_weight(payload, rag):
    requirements = REQUIREMENTS + " Monthly cost weight 3k."
    payload["criteria"][0]["weight"] = number("3", "Monthly cost weight 3k.")

    with pytest.raises(LLMError) as exc:
        extract_payload(payload, rag, requirements)

    assert exc.value.code == "invalid_response"


@pytest.mark.parametrize("literal, expected", [
    ("0", 0), ("-12.5", -12.5), ("1,000.5", 1000.5), ("1e3", 1000), (".5", 0.5)
])
def test_numeric_literal_parsing(literal, expected):
    assert NumericFact.model_validate(number(literal, f"Value is {literal}.")).value == expected


@pytest.mark.parametrize("literal", ["NaN", "inf", "1e500", "1e-500", "10-20", "ten", "100 USD", True])
def test_invalid_numeric_literal(literal):
    with pytest.raises(ValidationError):
        NumericFact.model_validate(number(literal, "Value is unavailable."))


@pytest.mark.parametrize("error, code, attempts", [
    (ResponseError("quota", status_code=429), "quota", 1),
    (ResponseError("unavailable", status_code=503), "unavailable", 2),
    (httpx.ReadTimeout("timeout"), "timeout", 1)
])
def test_provider_failures_use_existing_error_policy(rag, error, code, attempts):
    provider = Mock()
    provider.generate.side_effect = error

    with patch("app.llm.execution.sleep"):
        with pytest.raises(LLMError) as exc:
            DecisionExtractionService(provider, rag_service=rag).extract(REQUIREMENTS)

    assert exc.value.code == code
    assert provider.generate.call_count == attempts
    rag.provider.embed.assert_called_once()


def test_retry_respects_generation_budget(rag):
    provider = Mock()
    provider.generate.side_effect = ResponseError("unavailable", status_code=503)
    limiter = UsageLimiter("generation_limit", "Budget exhausted", (1, 60))

    with patch("app.llm.execution.sleep"):
        with pytest.raises(UsageLimitExceeded):
            DecisionExtractionService(provider, generation_limiter=limiter, rag_service=rag).extract(REQUIREMENTS)

    provider.generate.assert_called_once()


def test_transient_failure_retries_and_scores_once(payload, rag):
    provider = Mock()
    provider.generate.side_effect = [
        ResponseError("unavailable", status_code=503), mock_result(payload)
    ]
    limiter = Mock()

    with patch("app.llm.execution.sleep"), patch("app.decision.extraction.score_decision", wraps=score_decision) as scorer:
        result = DecisionExtractionService(
            provider, generation_limiter=limiter, rag_service=rag
        ).extract(REQUIREMENTS)

    assert result.scoring_result is not None
    assert provider.generate.call_count == 2
    assert limiter.acquire.call_count == 2
    rag.provider.embed.assert_called_once()
    scorer.assert_called_once()


def test_retrieval_failure_does_not_generate(provider):
    rag = Mock(spec=RAGService)
    rag.build_context.side_effect = RAGError("Knowledge retrieval is temporarily unavailable.")

    with pytest.raises(RAGError):
        DecisionExtractionService(provider, rag_service=rag).extract(REQUIREMENTS)

    provider.generate.assert_not_called()
