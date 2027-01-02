from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.decision.schemas import DecisionRequest, Evidence
from app.decision.scoring import score_decision
from app.decision.sensitivity import ValueChange, ValueScenario, WeightScenario, analyze_sensitivity


def make_request(criteria, alternatives, constraints=()):
    return DecisionRequest.model_validate({
        "requirements": "Compare the architecture alternatives.",
        "criteria": [
            {"id": key, "name": key, "unit": "units", "direction": direction, "weight": weight}
            for key, direction, weight in criteria
        ],
        "alternatives": [
            {
                "id": key, "name": key,
                "criterion_values": [
                    {"criterion_id": criterion_id, "value": value}
                    for criterion_id, value in values.items()
                ]
            }
            for key, values in alternatives.items()
        ],
        "constraints": list(constraints)
    })


@pytest.fixture
def request_data():
    return make_request(
        [("cost", "minimize", 3), ("throughput", "maximize", 1)],
        {
            "a": {"cost": 10, "throughput": 10},
            "b": {"cost": 20, "throughput": 30},
            "c": {"cost": 15, "throughput": 20}
        }
    )


def by_id(comparison):
    return {item.alternative_id: item for item in comparison.alternative_comparisons}


def test_one_at_a_time_weight_variations(request_data):
    result = analyze_sensitivity(request_data, [
        WeightScenario(id="equal", criterion_id="cost", weight=1),
        WeightScenario(id="ignore-cost", criterion_id="cost", weight=0),
        WeightScenario(id="higher-cost", criterion_id="cost", weight=6)
    ])

    assert result.baseline == score_decision(request_data)
    assert result.baseline_top_ranked_ids == ("a",)
    assert result.baseline_ties == {}
    equal, ignore, higher = result.scenarios
    assert equal.scoring_result.normalized_weights == {"cost": 0.5, "throughput": 0.5}
    assert equal.ties == {1: ("a", "b", "c")}
    assert equal.top_ranked_ids == ("a", "b", "c")
    assert equal.top_ranked_stable is False
    changes = by_id(equal)
    assert changes["a"].score_change == -0.25
    assert changes["a"].rank_change == 0
    assert changes["b"].score_change == 0.25
    assert changes["b"].rank_change == -2
    assert changes["c"].score_change == 0
    assert all(not item.feasibility_changed for item in changes.values())

    assert ignore.top_ranked_ids == ("b",)
    assert ignore.top_ranked_stable is False
    assert ignore.ties == {}
    assert ignore.scoring_result.normalized_weights == {"cost": 0, "throughput": 1}
    assert by_id(ignore)["a"].rank_change == 2
    assert by_id(ignore)["a"].score_change == -0.75
    assert higher.top_ranked_ids == ("a",)
    assert higher.top_ranked_stable is True
    assert higher.scoring_result.normalized_weights == pytest.approx({"cost": 6 / 7, "throughput": 1 / 7})
    assert result.top_ranked_stability == pytest.approx(1 / 3)
    assert all(item.changed_bounds == () for item in result.scenarios)


def test_value_scenario_recalculates_bounds_and_scores_of_untouched_alternatives(request_data):
    result = analyze_sensitivity(request_data, [
        ValueScenario(id="lower-b-cost", changes=[ValueChange(alternative_id="b", criterion_id="cost", value=5)])
    ])
    scenario, = result.scenarios

    assert result.baseline.normalization_bounds == {"cost": (10, 20), "throughput": (10, 30)}
    assert scenario.scoring_result.normalization_bounds == {"cost": (5, 15), "throughput": (10, 30)}
    assert scenario.changed_bounds == ("cost",)
    assert scenario.scoring_result.normalized_weights == result.baseline.normalized_weights
    assert scenario.top_ranked_ids == ("b",)
    assert scenario.top_ranked_stable is False
    changes = by_id(scenario)
    assert changes["a"].baseline.score == 0.75
    assert changes["a"].scenario.score == 0.375
    assert changes["a"].score_change == -0.375
    assert changes["a"].rank_change == 1
    assert changes["b"].score_change == 0.75
    assert changes["b"].rank_change == -2
    assert changes["c"].score_change == -0.375
    assert changes["c"].rank_change == 1


def test_multiple_value_changes_in_one_scenario(request_data):
    result = analyze_sensitivity(request_data, [
        ValueScenario(id="new-conditions", changes=[
            ValueChange(alternative_id="b", criterion_id="cost", value=10),
            ValueChange(alternative_id="a", criterion_id="throughput", value=30)
        ])
    ])
    scenario, = result.scenarios

    assert scenario.top_ranked_ids == ("a", "b")
    assert scenario.ties == {1: ("a", "b")}
    assert scenario.top_ranked_stable is False
    assert scenario.changed_bounds == ("cost", "throughput")
    assert [item.total_score for item in scenario.scoring_result.ranked_alternatives] == [1, 1, 0]


def test_scenarios_are_independent_and_preserve_inputs_and_evidence(request_data):
    request_data.evidence.append(Evidence(id="estimate", source="Budget estimate", excerpt="Cost is 20."))
    request_data.alternatives[1].criterion_values[0].evidence_ids = ["estimate"]
    scenarios = [
        WeightScenario(id="less-cost", criterion_id="cost", weight=1),
        ValueScenario(id="lower-b-cost", changes=[ValueChange(alternative_id="b", criterion_id="cost", value=5)]),
        WeightScenario(id="more-throughput", criterion_id="throughput", weight=2),
        ValueScenario(id="unchanged", changes=[ValueChange(alternative_id="b", criterion_id="cost", value=20)])
    ]
    original_request = request_data.model_dump()
    original_scenarios = [item.model_dump() for item in scenarios]

    with patch("app.decision.sensitivity.score_decision", wraps=score_decision) as scorer:
        result = analyze_sensitivity(request_data, scenarios)

    assert scorer.call_count == 5
    baseline, first, second, third, fourth = [call.args[0] for call in scorer.call_args_list]
    assert baseline.model_dump() == original_request
    assert [criterion.weight for criterion in first.criteria] == [1, 1]
    assert [criterion.weight for criterion in second.criteria] == [3, 1]
    assert second.alternatives[1].criterion_values[0].value == 5
    assert second.alternatives[1].criterion_values[0].evidence_ids == []
    assert [criterion.weight for criterion in third.criteria] == [3, 2]
    assert third.alternatives[1].criterion_values[0].value == 20
    assert third.alternatives[1].criterion_values[0].evidence_ids == ["estimate"]
    assert fourth.model_dump() == original_request
    assert result.scenarios[3].scoring_result == result.baseline
    assert result.scenarios[3].top_ranked_stable is True
    assert request_data.model_dump() == original_request
    assert [item.model_dump() for item in scenarios] == original_scenarios
    assert analyze_sensitivity(request_data, scenarios) == result


def test_feasibility_transitions_and_unavailable_deltas():
    request_data = make_request(
        [("cost", "minimize", 1), ("throughput", "maximize", 1)],
        {
            "a": {"cost": 10, "throughput": 10},
            "b": {"cost": 20, "throughput": 30},
            "c": {"cost": 30, "throughput": 50},
            "d": {"cost": None, "throughput": 15}
        },
        [{"id": "budget", "criterion_id": "cost", "operator": "<=", "threshold": 20}]
    )
    result = analyze_sensitivity(request_data, [
        ValueScenario(id="swap-eligibility", changes=[
            ValueChange(alternative_id="a", criterion_id="cost", value=25),
            ValueChange(alternative_id="b", criterion_id="throughput", value=None),
            ValueChange(alternative_id="c", criterion_id="cost", value=15),
            ValueChange(alternative_id="d", criterion_id="cost", value=10)
        ]),
        ValueScenario(id="excluded-status-change", changes=[
            ValueChange(alternative_id="c", criterion_id="cost", value=None),
            ValueChange(alternative_id="d", criterion_id="cost", value=30)
        ])
    ])

    scenario, excluded_changes = result.scenarios
    changes = by_id(scenario)
    assert result.baseline_top_ranked_ids == ("a", "b")
    assert scenario.top_ranked_ids == ("c", "d")
    assert scenario.top_ranked_stable is False
    assert (changes["a"].baseline.status, changes["a"].scenario.status) == ("ranked", "infeasible")
    assert (changes["b"].baseline.status, changes["b"].scenario.status) == ("ranked", "insufficient_information")
    assert (changes["c"].baseline.status, changes["c"].scenario.status) == ("infeasible", "ranked")
    assert (changes["d"].baseline.status, changes["d"].scenario.status) == ("insufficient_information", "ranked")
    assert changes["a"].scenario.score is None
    assert changes["c"].baseline.rank is None
    assert all(item.feasibility_changed for item in changes.values())
    assert all(item.score_change is None and item.rank_change is None for item in changes.values())
    assert scenario.changed_bounds == ("cost", "throughput")
    assert scenario.scoring_result.excluded_alternatives[0].reasons[0].constraint_id == "budget"

    changes = by_id(excluded_changes)
    assert (changes["c"].baseline.status, changes["c"].scenario.status) == ("infeasible", "insufficient_information")
    assert (changes["d"].baseline.status, changes["d"].scenario.status) == ("insufficient_information", "infeasible")
    assert changes["c"].feasibility_changed is True
    assert changes["c"].score_change is None
    assert excluded_changes.top_ranked_stable is True


def test_weight_variation_with_unknown_value_can_change_eligibility_and_bounds():
    request_data = make_request(
        [("cost", "minimize", 1), ("capacity", "maximize", 0)],
        {"a": {"cost": 10, "capacity": None}, "b": {"cost": 20, "capacity": 50}}
    )
    result = analyze_sensitivity(request_data, [WeightScenario(id="prefer-capacity", criterion_id="capacity", weight=1)])
    scenario, = result.scenarios

    assert result.baseline_top_ranked_ids == ("a",)
    assert scenario.top_ranked_ids == ("b",)
    assert scenario.top_ranked_stable is False
    assert scenario.changed_bounds == ("cost",)
    change = by_id(scenario)["a"]
    assert change.baseline.status == "ranked"
    assert change.scenario.status == "insufficient_information"
    assert change.feasibility_changed is True
    assert change.score_change is None
    assert scenario.scoring_result.excluded_alternatives[0].reasons[0].code == "missing_weighted_value"


def test_tied_baseline_winners_require_the_same_top_set():
    request_data = make_request(
        [("x", "maximize", 1), ("y", "maximize", 1)],
        {"z": {"x": 0, "y": 1}, "a": {"x": 1, "y": 0}, "b": {"x": 0, "y": 0}}
    )
    result = analyze_sensitivity(request_data, [
        WeightScenario(id="control", criterion_id="x", weight=1),
        WeightScenario(id="prefer-x", criterion_id="x", weight=2)
    ])

    assert result.baseline_ties == {1: ("a", "z")}
    assert result.baseline_top_ranked_ids == ("a", "z")
    control, prefer = result.scenarios
    assert control.top_ranked_stable is True
    assert control.ties == result.baseline_ties
    assert prefer.top_ranked_ids == ("a",)
    assert prefer.top_ranked_stable is False
    assert prefer.ties == {}
    assert result.top_ranked_stability == 0.5


def test_ties_follow_scorers_ranking_precision():
    request_data = make_request(
        [("x", "maximize", 1)],
        {"z": {"x": 1}, "a": {"x": 1 - 1e-13}, "b": {"x": 0}}
    )
    result = analyze_sensitivity(request_data, [
        ValueScenario(id="separate-scores", changes=[
            ValueChange(alternative_id="a", criterion_id="x", value=1 - 1e-9)
        ])
    ])

    assert result.baseline_ties == {1: ("a", "z")}
    assert result.baseline_top_ranked_ids == ("a", "z")
    scenario, = result.scenarios
    assert scenario.top_ranked_ids == ("z",)
    assert scenario.ties == {}
    assert scenario.top_ranked_stable is False
    assert scenario.changed_bounds == ()


@pytest.mark.parametrize("mandatory", [False, True])
def test_zero_weight_can_restore_eligibility_only_for_nonmandatory_values(mandatory):
    constraints = [
        {"id": "minimum", "criterion_id": "capacity", "operator": ">=", "threshold": 5}
    ] if mandatory else []
    request_data = make_request(
        [("cost", "minimize", 1), ("capacity", "maximize", 1)],
        {"a": {"cost": 10, "capacity": None}, "b": {"cost": 20, "capacity": 50}},
        constraints
    )
    result = analyze_sensitivity(request_data, [WeightScenario(id="ignore-capacity", criterion_id="capacity", weight=0)])
    scenario, = result.scenarios
    change = by_id(scenario)["a"]

    assert change.baseline.status == "insufficient_information"
    assert change.scenario.status == ("insufficient_information" if mandatory else "ranked")
    assert change.feasibility_changed == (not mandatory)
    assert scenario.top_ranked_stable is mandatory
    assert change.score_change is None


def test_no_baseline_winner_makes_stability_undefined():
    request_data = make_request(
        [("capacity", "maximize", 1)],
        {"a": {"capacity": 5}, "b": {"capacity": None}},
        [{"id": "minimum", "criterion_id": "capacity", "operator": ">=", "threshold": 10}]
    )
    result = analyze_sensitivity(request_data, [
        ValueScenario(id="recovered", changes=[ValueChange(alternative_id="a", criterion_id="capacity", value=20)]),
        ValueScenario(id="still-excluded", changes=[ValueChange(alternative_id="b", criterion_id="capacity", value=5)])
    ])

    assert result.baseline_top_ranked_ids == ()
    assert result.baseline_ties == {}
    assert result.top_ranked_stability is None
    assert result.scenarios[0].top_ranked_ids == ("a",)
    assert result.scenarios[1].top_ranked_ids == ()
    assert all(item.top_ranked_stable is None for item in result.scenarios)
    assert result.scenarios[0].changed_bounds == ("capacity",)
    recovered = by_id(result.scenarios[0])["a"]
    assert recovered.baseline.score is None
    assert recovered.scenario.score == 0.5
    assert recovered.score_change is None


def test_scenario_without_any_eligible_alternative_loses_baseline_winner():
    request_data = make_request(
        [("capacity", "maximize", 1)],
        {"a": {"capacity": 20}, "b": {"capacity": 10}},
        [{"id": "minimum", "criterion_id": "capacity", "operator": ">=", "threshold": 10}]
    )
    result = analyze_sensitivity(request_data, [
        ValueScenario(id="capacity-loss", changes=[
            ValueChange(alternative_id="a", criterion_id="capacity", value=5),
            ValueChange(alternative_id="b", criterion_id="capacity", value=None)
        ])
    ])

    scenario, = result.scenarios
    assert scenario.scoring_result.ranked_alternatives == []
    assert scenario.scoring_result.normalization_bounds == {"capacity": None}
    assert scenario.top_ranked_ids == ()
    assert scenario.ties == {}
    assert scenario.top_ranked_stable is False
    assert result.top_ranked_stability == 0
    assert all(item.rank_change is None for item in scenario.alternative_comparisons)


@pytest.mark.parametrize("weight", [-1, True, "1", float("inf"), float("nan"), None])
def test_invalid_scenario_weights(weight):
    with pytest.raises(ValidationError):
        WeightScenario(id="invalid", criterion_id="cost", weight=weight)


@pytest.mark.parametrize("value", [True, "1", float("inf"), float("-inf"), float("nan")])
def test_invalid_scenario_measurements(value):
    with pytest.raises(ValidationError):
        ValueChange(alternative_id="a", criterion_id="cost", value=value)


@pytest.mark.parametrize("identifier", ["", "invalid id", "../scenario"])
def test_invalid_scenario_ids(identifier):
    with pytest.raises(ValidationError):
        WeightScenario(id=identifier, criterion_id="cost", weight=1)


def test_value_scenario_requires_changes_and_rejects_duplicate_targets():
    with pytest.raises(ValidationError):
        ValueScenario(id="empty", changes=[])

    with pytest.raises(ValidationError, match="unique per alternative and criterion"):
        ValueScenario(id="duplicate", changes=[
            ValueChange(alternative_id="a", criterion_id="cost", value=1),
            ValueChange(alternative_id=" a ", criterion_id="cost", value=2)
        ])

    with pytest.raises(ValidationError):
        ValueChange(alternative_id="a", criterion_id="cost")


def test_cannot_mix_weight_and_value_updates_in_a_scenario(request_data):
    with pytest.raises(ValidationError):
        analyze_sensitivity(request_data, [{
            "id": "mixed", "criterion_id": "cost", "weight": 1,
            "changes": [{"alternative_id": "a", "criterion_id": "cost", "value": 5}]
        }])


def test_duplicate_scenario_ids_and_empty_batch(request_data):
    with pytest.raises(ValidationError):
        analyze_sensitivity(request_data, [])

    with pytest.raises(ValueError, match="Scenario IDs must be unique"):
        analyze_sensitivity(request_data, [
            WeightScenario(id="same", criterion_id="cost", weight=1),
            ValueScenario(id="same", changes=[ValueChange(alternative_id="a", criterion_id="cost", value=2)])
        ])


@pytest.mark.parametrize("scenario", [
    WeightScenario(id="unknown-criterion", criterion_id="other", weight=1),
    ValueScenario(id="unknown-alt", changes=[ValueChange(alternative_id="other", criterion_id="cost", value=1)]),
    ValueScenario(id="unknown-criterion", changes=[ValueChange(alternative_id="a", criterion_id="other", value=1)])
])
def test_unknown_scenario_references(request_data, scenario):
    with pytest.raises(ValueError, match="references an unknown"):
        analyze_sensitivity(request_data, [scenario])


def test_scenario_cannot_zero_all_weights():
    request_data = make_request(
        [("cost", "minimize", 1), ("capacity", "maximize", 0)],
        {"a": {"cost": 10, "capacity": 5}, "b": {"cost": 20, "capacity": 10}}
    )
    before = request_data.model_dump()

    with pytest.raises(ValidationError, match="positive weight"):
        analyze_sensitivity(request_data, [WeightScenario(id="all-zero", criterion_id="cost", weight=0)])

    assert request_data.model_dump() == before


def test_mutated_scenario_is_revalidated(request_data):
    weight = WeightScenario(id="invalid-weight", criterion_id="cost", weight=1)
    weight.weight = -1

    with pytest.raises(ValidationError):
        analyze_sensitivity(request_data, [weight])

    change = ValueChange(alternative_id="a", criterion_id="cost", value=1)
    scenario = ValueScenario(id="duplicate-changes", changes=[change])
    scenario.changes.append(change)

    with pytest.raises(ValidationError, match="unique per alternative and criterion"):
        analyze_sensitivity(request_data, [scenario])


def test_invalid_scenario_does_not_change_request(request_data):
    before = request_data.model_dump()
    scenario = ValueScenario(id="invalid-pair", changes=[
        ValueChange(alternative_id="a", criterion_id="cost", value=5),
        ValueChange(alternative_id="unknown", criterion_id="cost", value=5)
    ])

    with pytest.raises(ValueError, match="unknown alternative/criterion pair"):
        analyze_sensitivity(request_data, [scenario])

    assert request_data.model_dump() == before
