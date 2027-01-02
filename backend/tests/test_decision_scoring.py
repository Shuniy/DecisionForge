from math import isfinite
from sys import float_info

import pytest
from pydantic import ValidationError

from app.decision.schemas import DecisionRequest
from app.decision.scoring import score_decision


def make_request(criteria, alternatives, constraints=()):
    return DecisionRequest.model_validate({
        "requirements": "Compare the supplied architecture alternatives.",
        "criteria": [
            {"id": key, "name": key, "unit": "units", "direction": direction, "weight": weight}
            for key, direction, weight in criteria
        ],
        "alternatives": [
            {
                "id": key,
                "name": key,
                "criterion_values": [
                    {"criterion_id": criterion_id, "value": value}
                    for criterion_id, value in values.items()
                ]
            }
            for key, values in alternatives.items()
        ],
        "constraints": list(constraints)
    })


def test_weighted_scores_and_contributions():
    request = make_request(
        [("cost", "minimize", 3), ("throughput", "maximize", 1)],
        {
            "a": {"cost": 100, "throughput": 30},
            "b": {"cost": 200, "throughput": 60},
            "c": {"cost": 150, "throughput": 90}
        }
    )

    result = score_decision(request)

    assert result.normalized_weights == {"cost": 0.75, "throughput": 0.25}
    assert result.normalization_bounds == {"cost": (100, 200), "throughput": (30, 90)}
    assert result.excluded_alternatives == []
    assert [item.alternative_id for item in result.ranked_alternatives] == ["a", "c", "b"]
    assert [item.rank for item in result.ranked_alternatives] == [1, 2, 3]
    assert [item.total_score for item in result.ranked_alternatives] == pytest.approx([0.75, 0.625, 0.125])

    middle = result.ranked_alternatives[1]
    cost, throughput = middle.criterion_contributions
    assert (cost.criterion_id, cost.value, cost.normalized_value) == ("cost", 150, 0.5)
    assert cost.normalized_weight == 0.75
    assert cost.contribution == 0.375
    assert (throughput.criterion_id, throughput.value, throughput.normalized_value) == ("throughput", 90, 1)
    assert throughput.normalized_weight == 0.25
    assert throughput.contribution == 0.25
    for item in result.ranked_alternatives:
        assert item.total_score == pytest.approx(sum(c.contribution for c in item.criterion_contributions))


def test_excluded_alternatives_do_not_affect_bounds():
    request = make_request(
        [("cost", "minimize", 3), ("throughput", "maximize", 1)],
        {
            "a": {"cost": 10, "throughput": 10},
            "b": {"cost": 20, "throughput": 30},
            "over-budget": {"cost": 100, "throughput": 10000},
            "incomplete": {"cost": 0, "throughput": None}
        },
        [{"id": "budget", "criterion_id": "cost", "operator": "<=", "threshold": 20}]
    )

    result = score_decision(request)

    assert result.normalization_bounds == {"cost": (10, 20), "throughput": (10, 30)}
    assert [item.alternative_id for item in result.ranked_alternatives] == ["a", "b"]
    assert [item.total_score for item in result.ranked_alternatives] == [0.75, 0.25]

    over_budget, incomplete = result.excluded_alternatives
    assert over_budget.alternative_id == "over-budget"
    assert over_budget.status == "infeasible"
    reason = over_budget.reasons[0]
    assert (reason.code, reason.criterion_id, reason.constraint_id) == (
        "constraint_violation", "cost", "budget"
    )
    assert "observed 100.0" in reason.message
    assert incomplete.alternative_id == "incomplete"
    assert incomplete.status == "insufficient_information"
    assert incomplete.reasons[0].code == "missing_weighted_value"
    assert incomplete.reasons[0].criterion_id == "throughput"


@pytest.mark.parametrize("operator, eligible", [
    ("<", {"below"}),
    ("<=", {"below", "equal"}),
    ("==", {"equal"}),
    (">=", {"equal", "above"}),
    (">", {"above"})
])
def test_constraint_operators_at_threshold(operator, eligible):
    request = make_request(
        [("value", "maximize", 1)],
        {"below": {"value": 9}, "equal": {"value": 10}, "above": {"value": 11}},
        [{"id": "limit", "criterion_id": "value", "operator": operator, "threshold": 10}]
    )

    result = score_decision(request)

    assert {item.alternative_id for item in result.ranked_alternatives} == eligible
    assert {item.alternative_id for item in result.excluded_alternatives} == {"below", "equal", "above"} - eligible
    for item in result.excluded_alternatives:
        assert item.status == "infeasible"
        assert item.reasons[0].code == "constraint_violation"
        assert item.reasons[0].constraint_id == "limit"


def test_unknown_mandatory_and_weighted_values_and_multiple_reasons():
    request = make_request(
        [("cost", "minimize", 1), ("capacity", "maximize", 0)],
        {
            "sufficient": {"cost": 0, "capacity": 5},
            "unknown-capacity": {"cost": 1, "capacity": None},
            "unknown-cost": {"cost": None, "capacity": 6},
            "both-missing": {"cost": None, "capacity": None},
            "violation-and-missing": {"cost": None, "capacity": 0}
        },
        [
            {"id": "minimum", "criterion_id": "capacity", "operator": ">=", "threshold": 5},
            {"id": "maximum", "criterion_id": "capacity", "operator": "<=", "threshold": 10}
        ]
    )

    result = score_decision(request)

    assert len(result.ranked_alternatives) == 1
    winner = result.ranked_alternatives[0]
    assert (winner.alternative_id, winner.rank, winner.total_score) == ("sufficient", 1, 0.5)
    assert winner.criterion_contributions[0].value == 0
    excluded = {item.alternative_id: item for item in result.excluded_alternatives}
    assert excluded["unknown-capacity"].status == "insufficient_information"
    assert [(reason.code, reason.constraint_id) for reason in excluded["unknown-capacity"].reasons] == [
        ("missing_constraint_value", "minimum"), ("missing_constraint_value", "maximum")
    ]
    assert excluded["unknown-cost"].status == "insufficient_information"
    assert [reason.code for reason in excluded["unknown-cost"].reasons] == ["missing_weighted_value"]
    assert excluded["both-missing"].status == "insufficient_information"
    assert [reason.code for reason in excluded["both-missing"].reasons] == [
        "missing_constraint_value", "missing_constraint_value", "missing_weighted_value"
    ]
    assert excluded["violation-and-missing"].status == "infeasible"
    assert [reason.code for reason in excluded["violation-and-missing"].reasons] == [
        "constraint_violation", "missing_weighted_value"
    ]


def test_unknown_nonmandatory_zero_weight_values_are_ignored():
    request = make_request(
        [("cost", "minimize", 2), ("optional", "maximize", 0), ("unknown", "minimize", 0)],
        {
            "a": {"cost": 10, "optional": None, "unknown": None},
            "b": {"cost": 20, "optional": 50, "unknown": None},
            "c": {"cost": 30, "optional": 100, "unknown": None}
        }
    )

    result = score_decision(request)

    assert result.excluded_alternatives == []
    assert result.normalized_weights == {"cost": 1, "optional": 0, "unknown": 0}
    assert result.normalization_bounds == {"cost": (10, 30), "optional": (50, 100), "unknown": None}
    assert [item.total_score for item in result.ranked_alternatives] == [1, 0.5, 0]
    _, optional, unknown = result.ranked_alternatives[0].criterion_contributions
    assert (optional.value, optional.normalized_value, optional.normalized_weight, optional.contribution) == (None, None, 0, 0)
    assert (unknown.value, unknown.normalized_value, unknown.contribution) == (None, None, 0)
    known_optional = result.ranked_alternatives[2].criterion_contributions[1]
    assert (known_optional.value, known_optional.normalized_value, known_optional.contribution) == (100, 1, 0)


def test_reports_all_constraint_failures_even_for_zero_weight_criteria():
    request = make_request(
        [("cost", "minimize", 0), ("capacity", "maximize", 1)],
        {"feasible": {"cost": 10, "capacity": 10}, "infeasible": {"cost": 20, "capacity": 5}},
        [
            {"id": "budget", "criterion_id": "cost", "operator": "<=", "threshold": 10},
            {"id": "minimum", "criterion_id": "capacity", "operator": ">=", "threshold": 10}
        ]
    )

    result = score_decision(request)

    assert [item.alternative_id for item in result.ranked_alternatives] == ["feasible"]
    failure = result.excluded_alternatives[0]
    assert failure.status == "infeasible"
    assert [(reason.code, reason.constraint_id) for reason in failure.reasons] == [
        ("constraint_violation", "budget"), ("constraint_violation", "minimum")
    ]


@pytest.mark.parametrize("values, statuses", [
    ((1, 2), ["infeasible", "infeasible"]),
    ((None, None), ["insufficient_information", "insufficient_information"]),
    ((1, None), ["infeasible", "insufficient_information"])
])
def test_no_rankable_alternatives(values, statuses):
    request = make_request(
        [("capacity", "maximize", 4)],
        {"a": {"capacity": values[0]}, "b": {"capacity": values[1]}},
        [{"id": "minimum", "criterion_id": "capacity", "operator": ">=", "threshold": 3}]
    )

    result = score_decision(request)

    assert result.ranked_alternatives == []
    assert result.normalization_bounds == {"capacity": None}
    assert result.normalized_weights == {"capacity": 1}
    assert [item.status for item in result.excluded_alternatives] == statuses
    assert all(item.reasons for item in result.excluded_alternatives)


def test_constant_criteria_in_both_directions():
    request = make_request(
        [("cost", "minimize", 3), ("gain", "maximize", 1)],
        {"a": {"cost": 0, "gain": -5}, "b": {"cost": 0, "gain": -5}}
    )

    result = score_decision(request)

    assert result.normalization_bounds == {"cost": (0, 0), "gain": (-5, -5)}
    for item in result.ranked_alternatives:
        assert item.total_score == 0.5
        assert item.rank == 1
        assert [c.normalized_value for c in item.criterion_contributions] == [0.5, 0.5]
        assert [c.contribution for c in item.criterion_contributions] == [0.375, 0.125]


def test_ties_share_rank_and_use_id_order():
    request = make_request(
        [("x", "maximize", 1), ("y", "maximize", 1)],
        {"z": {"x": 0, "y": 1}, "a": {"x": 1, "y": 0}, "b": {"x": 0, "y": 0}}
    )

    result = score_decision(request)

    assert [(item.alternative_id, item.rank, item.total_score) for item in result.ranked_alternatives] == [
        ("a", 1, 0.5), ("z", 1, 0.5), ("b", 3, 0.0)
    ]

    request.alternatives.reverse()
    assert score_decision(request) == result


def test_ties_at_ranking_precision_preserve_scores():
    request = make_request(
        [("x", "maximize", 1)],
        {"z": {"x": 1}, "a": {"x": 1 - 1e-13}, "b": {"x": 0}}
    )

    result = score_decision(request)

    assert [(item.alternative_id, item.rank) for item in result.ranked_alternatives] == [
        ("a", 1), ("z", 1), ("b", 3)
    ]
    assert result.ranked_alternatives[0].total_score == 1 - 1e-13
    assert result.ranked_alternatives[1].total_score == 1


def test_relative_weight_scale_and_nonmutation():
    request = make_request(
        [("x", "maximize", 1), ("y", "minimize", 2)],
        {"a": {"x": -10, "y": 5}, "b": {"x": 10, "y": 10}}
    )
    before = request.model_dump()

    first = score_decision(request)
    assert score_decision(request) == first
    assert request.model_dump() == before
    assert first.normalized_weights == pytest.approx({"x": 1 / 3, "y": 2 / 3})
    assert [item.total_score for item in first.ranked_alternatives] == pytest.approx([2 / 3, 1 / 3])

    for criterion in request.criteria:
        criterion.weight *= 10
    assert score_decision(request) == first


def test_finite_extreme_weights_and_values_do_not_overflow():
    largest = float_info.max
    request = make_request(
        [("x", "maximize", largest), ("y", "minimize", largest)],
        {
            "best": {"x": largest, "y": -largest},
            "middle": {"x": 0, "y": 0},
            "worst": {"x": -largest, "y": largest}
        }
    )

    result = score_decision(request)

    assert result.normalized_weights == {"x": 0.5, "y": 0.5}
    assert result.normalization_bounds == {"x": (-largest, largest), "y": (-largest, largest)}
    assert [item.total_score for item in result.ranked_alternatives] == [1.0, 0.5, 0.0]
    assert all(isfinite(item.total_score) for item in result.ranked_alternatives)


def test_tiny_positive_weight_still_requires_a_value():
    request = make_request(
        [("x", "maximize", float_info.max), ("y", "minimize", 1e-300)],
        {"a": {"x": 1, "y": None}, "b": {"x": 2, "y": 1}}
    )

    result = score_decision(request)

    assert [item.alternative_id for item in result.ranked_alternatives] == ["b"]
    assert result.excluded_alternatives[0].status == "insufficient_information"
    assert result.excluded_alternatives[0].reasons[0].criterion_id == "y"


@pytest.mark.parametrize("weight", [-1, 0, float("nan")])
def test_rejects_invalid_weights_after_request_mutation(weight):
    request = make_request(
        [("x", "maximize", 1)], {"a": {"x": 1}, "b": {"x": 2}}
    )
    request.criteria[0].weight = weight

    with pytest.raises(ValidationError):
        score_decision(request)


def test_rejects_missing_entry_after_request_mutation():
    request = make_request(
        [("x", "maximize", 1), ("y", "maximize", 1)],
        {"a": {"x": 1, "y": 2}, "b": {"x": 2, "y": 3}}
    )
    request.alternatives[0].criterion_values.pop()

    with pytest.raises(ValidationError, match="missing criterion values for y"):
        score_decision(request)
