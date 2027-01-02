import pytest
from pydantic import ValidationError

from app.decision.schemas import DecisionRequest


@pytest.fixture
def payload():
    return {
        "requirements": "Choose a service architecture within the monthly budget.",
        "criteria": [
            {
                "id": "cost", "name": "Monthly cost", "unit": "USD/month",
                "direction": "minimize", "weight": 2
            },
            {
                "id": "throughput", "name": "Throughput", "unit": "requests/s",
                "direction": "maximize", "weight": 1
            }
        ],
        "alternatives": [
            {
                "id": "monolith", "name": "Modular monolith",
                "criterion_values": [
                    {"criterion_id": "cost", "value": 80, "evidence_ids": ["estimate-1"]},
                    {"criterion_id": "throughput", "value": 100}
                ]
            },
            {
                "id": "services", "name": "Separate services",
                "criterion_values": [
                    {"criterion_id": "cost", "value": 120, "evidence_ids": ["estimate-1"]},
                    {"criterion_id": "throughput", "value": 200}
                ]
            }
        ],
        "constraints": [
            {"id": "budget", "criterion_id": "cost", "operator": "<=", "threshold": 100}
        ],
        "evidence": [
            {
                "id": "estimate-1", "source": "Example cost estimate, section 1",
                "excerpt": "Monolith: 80 USD/month. Separate services: 120 USD/month."
            }
        ]
    }


def test_valid_decision_request(payload):
    request = DecisionRequest.model_validate(payload)

    assert request.criteria[0].weight == 2
    assert request.criteria[1].direction == "maximize"
    assert request.constraints[0].threshold == 100
    assert request.alternatives[1].criterion_values[0].value == 120
    assert request.alternatives[0].criterion_values[0].evidence_ids == ["estimate-1"]
    assert request.missing_criterion_values == []
    assert DecisionRequest.model_validate_json(request.model_dump_json()) == request


def test_missing_values_remain_unknown(payload):
    payload["alternatives"][0]["criterion_values"][0]["value"] = 0
    payload["alternatives"][0]["criterion_values"][1]["value"] = None
    payload["alternatives"][1]["criterion_values"][0]["value"] = None
    payload["criteria"][0]["weight"] = 0

    request = DecisionRequest.model_validate(payload)

    assert request.alternatives[0].criterion_values[0].value == 0
    assert request.alternatives[1].criterion_values[0].value is None
    assert request.criteria[0].weight == 0
    assert request.missing_criterion_values == [
        ("monolith", "throughput"), ("services", "cost")
    ]
    restored = DecisionRequest.model_validate_json(request.model_dump_json())
    assert restored.missing_criterion_values == request.missing_criterion_values


def test_optional_constraints_and_evidence(payload):
    del payload["constraints"]
    del payload["evidence"]
    for alternative in payload["alternatives"]:
        alternative["criterion_values"][0].pop("evidence_ids")

    request = DecisionRequest.model_validate(payload)

    assert request.constraints == []
    assert request.evidence == []
    assert request.alternatives[0].criterion_values[0].evidence_ids == []


@pytest.mark.parametrize("path", [
    ("requirements",),
    ("alternatives",),
    ("criteria",),
    ("alternatives", 0, "id"),
    ("alternatives", 0, "name"),
    ("alternatives", 0, "criterion_values"),
    ("alternatives", 0, "criterion_values", 0, "criterion_id"),
    ("alternatives", 0, "criterion_values", 0, "value"),
    ("criteria", 0, "id"),
    ("criteria", 0, "name"),
    ("criteria", 0, "unit"),
    ("criteria", 0, "direction"),
    ("criteria", 0, "weight"),
    ("constraints", 0, "id"),
    ("constraints", 0, "criterion_id"),
    ("constraints", 0, "operator"),
    ("constraints", 0, "threshold"),
    ("evidence", 0, "id"),
    ("evidence", 0, "source"),
    ("evidence", 0, "excerpt")
])
def test_required_fields(payload, path):
    container = payload
    for key in path[:-1]:
        container = container[key]
    del container[path[-1]]

    with pytest.raises(ValidationError):
        DecisionRequest.model_validate(payload)


@pytest.mark.parametrize("path, value", [
    (("requirements",), " \n "),
    (("alternatives",), []),
    (("criteria",), []),
    (("alternatives", 0, "name"), " "),
    (("alternatives", 0, "criterion_values"), []),
    (("criteria", 0, "name"), ""),
    (("criteria", 0, "unit"), " "),
    (("criteria", 0, "direction"), "lowest"),
    (("constraints", 0, "operator"), "approximately"),
    (("constraints", 0, "threshold"), None),
    (("evidence", 0, "source"), " "),
    (("evidence", 0, "excerpt"), "")
])
def test_invalid_fields(payload, path, value):
    container = payload
    for key in path[:-1]:
        container = container[key]
    container[path[-1]] = value

    with pytest.raises(ValidationError):
        DecisionRequest.model_validate(payload)


@pytest.mark.parametrize("identifier", ["", " ", "bad id", "../cost", "-cost", "a" * 65])
def test_invalid_identifiers(payload, identifier):
    payload["criteria"][0]["id"] = identifier

    with pytest.raises(ValidationError):
        DecisionRequest.model_validate(payload)


def test_requires_multiple_alternatives(payload):
    payload["alternatives"].pop()

    with pytest.raises(ValidationError):
        DecisionRequest.model_validate(payload)


@pytest.mark.parametrize("value", [-1, float("inf"), float("-inf"), float("nan"), True, "1", None])
def test_invalid_weight(payload, value):
    payload["criteria"][0]["weight"] = value

    with pytest.raises(ValidationError):
        DecisionRequest.model_validate(payload)


def test_all_zero_weights(payload):
    for criterion in payload["criteria"]:
        criterion["weight"] = 0

    with pytest.raises(ValidationError, match="positive weight"):
        DecisionRequest.model_validate(payload)


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan"), False, "80"])
def test_invalid_numeric_values(payload, value):
    payload["alternatives"][0]["criterion_values"][0]["value"] = value
    with pytest.raises(ValidationError):
        DecisionRequest.model_validate(payload)

    payload["alternatives"][0]["criterion_values"][0]["value"] = 80
    payload["constraints"][0]["threshold"] = value
    with pytest.raises(ValidationError):
        DecisionRequest.model_validate(payload)


@pytest.mark.parametrize("collection", ["alternatives", "criteria", "constraints", "evidence"])
def test_duplicate_ids(payload, collection):
    duplicate = dict(payload[collection][0])
    duplicate["id"] = f" {duplicate['id']} "
    payload[collection].append(duplicate)

    with pytest.raises(ValidationError, match="IDs must be unique"):
        DecisionRequest.model_validate(payload)


def test_duplicate_criterion_value(payload):
    values = payload["alternatives"][0]["criterion_values"]
    values.append({"criterion_id": "cost", "value": 90})

    with pytest.raises(ValidationError, match="Criterion values must be unique"):
        DecisionRequest.model_validate(payload)


def test_duplicate_evidence_reference(payload):
    payload["alternatives"][0]["criterion_values"][0]["evidence_ids"].append("estimate-1")

    with pytest.raises(ValidationError, match="Evidence references must be unique"):
        DecisionRequest.model_validate(payload)


def test_unknown_criterion_reference(payload):
    payload["alternatives"][0]["criterion_values"][0]["criterion_id"] = "other"

    with pytest.raises(ValidationError, match="unknown criteria"):
        DecisionRequest.model_validate(payload)


def test_missing_criterion_entry(payload):
    payload["alternatives"][0]["criterion_values"].pop()

    with pytest.raises(ValidationError, match="missing criterion values for throughput"):
        DecisionRequest.model_validate(payload)


def test_unknown_constraint_reference(payload):
    payload["constraints"][0]["criterion_id"] = "other"

    with pytest.raises(ValidationError, match="unknown criterion"):
        DecisionRequest.model_validate(payload)


def test_unknown_evidence_reference(payload):
    payload["alternatives"][0]["criterion_values"][0]["evidence_ids"] = ["unknown"]

    with pytest.raises(ValidationError, match="unknown evidence"):
        DecisionRequest.model_validate(payload)


def test_rejects_undeclared_fields(payload):
    payload["criteria"][0]["score"] = 0.5

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        DecisionRequest.model_validate(payload)
