from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter, field_validator

from app.decision.schemas import (
    DecisionRequest, FiniteNumber, Identifier, Weight, _DecisionModel, _unique_ids
)
from app.decision.scoring import ScoringResult, score_decision


class WeightScenario(_DecisionModel):
    id: Identifier
    criterion_id: Identifier
    weight: Weight


class ValueChange(_DecisionModel):
    alternative_id: Identifier
    criterion_id: Identifier
    value: FiniteNumber | None


class ValueScenario(_DecisionModel):
    id: Identifier
    changes: list[ValueChange] = Field(min_length=1)

    @field_validator("changes")
    @classmethod
    def validate_changes(cls, changes: list[ValueChange]) -> list[ValueChange]:
        pairs = {(change.alternative_id, change.criterion_id) for change in changes}
        if len(pairs) != len(changes):
            raise ValueError("Scenario value changes must be unique per alternative and criterion.")
        return changes


SensitivityScenario = WeightScenario | ValueScenario
AlternativeStatus = Literal["ranked", "infeasible", "insufficient_information"]


@dataclass(frozen=True)
class AlternativeOutcome:
    status: AlternativeStatus
    score: float | None = None
    rank: int | None = None


@dataclass(frozen=True)
class AlternativeComparison:
    alternative_id: str
    baseline: AlternativeOutcome
    scenario: AlternativeOutcome

    @property
    def score_change(self) -> float | None:
        if self.baseline.score is None or self.scenario.score is None:
            return None
        return self.scenario.score - self.baseline.score

    @property
    def rank_change(self) -> int | None:
        if self.baseline.rank is None or self.scenario.rank is None:
            return None
        return self.scenario.rank - self.baseline.rank

    @property
    def feasibility_changed(self) -> bool:
        return self.baseline.status != self.scenario.status


@dataclass(frozen=True)
class ScenarioComparison:
    scenario: SensitivityScenario
    scoring_result: ScoringResult
    alternative_comparisons: list[AlternativeComparison]
    ties: dict[int, tuple[str, ...]]
    top_ranked_ids: tuple[str, ...]
    top_ranked_stable: bool | None
    changed_bounds: tuple[str, ...]


@dataclass(frozen=True)
class SensitivityResult:
    baseline: ScoringResult
    baseline_ties: dict[int, tuple[str, ...]]
    baseline_top_ranked_ids: tuple[str, ...]
    scenarios: list[ScenarioComparison]

    @property
    def top_ranked_stability(self) -> float | None:
        """Fraction of supplied scenarios preserving the baseline's top-ranked set."""
        if not self.baseline_top_ranked_ids:
            return None
        stable_count = sum(item.top_ranked_stable is True for item in self.scenarios)
        return stable_count / len(self.scenarios)


def _apply_scenario(request: DecisionRequest, scenario: SensitivityScenario) -> DecisionRequest:
    modified = request.model_copy(deep=True)
    if isinstance(scenario, WeightScenario):
        criteria = {criterion.id: criterion for criterion in modified.criteria}
        if scenario.criterion_id not in criteria:
            raise ValueError(f"Scenario {scenario.id} references an unknown criterion: {scenario.criterion_id}.")
        criteria[scenario.criterion_id].weight = scenario.weight
    else:
        values = {
            (alternative.id, value.criterion_id): value
            for alternative in modified.alternatives
            for value in alternative.criterion_values
        }
        for change in scenario.changes:
            key = (change.alternative_id, change.criterion_id)
            if key not in values:
                raise ValueError(f"Scenario {scenario.id} references an unknown alternative/criterion pair: {key}.")
            value = values[key]
            if value.value != change.value:
                value.value = change.value
                # A hypothetical measurement needs its own supporting evidence.
                value.evidence_ids = []
    return modified


def _outcomes(result: ScoringResult) -> dict[str, AlternativeOutcome]:
    outcomes = {
        item.alternative_id: AlternativeOutcome("ranked", item.total_score, item.rank)
        for item in result.ranked_alternatives
    }
    outcomes.update({
        item.alternative_id: AlternativeOutcome(item.status)
        for item in result.excluded_alternatives
    })
    return outcomes


def _ties(result: ScoringResult) -> dict[int, tuple[str, ...]]:
    groups: dict[int, list[str]] = {}
    for item in result.ranked_alternatives:
        groups.setdefault(item.rank, []).append(item.alternative_id)
    return {rank: tuple(ids) for rank, ids in groups.items() if len(ids) > 1}


def _top_ranked(result: ScoringResult) -> tuple[str, ...]:
    return tuple(item.alternative_id for item in result.ranked_alternatives if item.rank == 1)


def analyze_sensitivity(
    request: DecisionRequest, scenarios: list[SensitivityScenario]
) -> SensitivityResult:
    """Compare independent hypothetical scenarios using fresh scorer bounds.

    Each weight scenario replaces a single raw weight; each value scenario
    replaces the specified alternative/criterion measurements. A missing
    baseline winner makes top-ranked stability undefined.
    """
    request = DecisionRequest.model_validate(request.model_dump())
    # Revalidate mutable scenario models, including nested value changes.
    scenario_data = [
        scenario.model_dump() if isinstance(scenario, (WeightScenario, ValueScenario)) else scenario
        for scenario in scenarios
    ]
    scenario_schema = TypeAdapter(Annotated[list[SensitivityScenario], Field(min_length=1)])
    validated = scenario_schema.validate_python(scenario_data)
    _unique_ids([scenario.id for scenario in validated], "Scenario IDs")

    baseline = score_decision(request)
    baseline_outcomes = _outcomes(baseline)
    baseline_top = _top_ranked(baseline)
    comparisons = []
    for scenario in validated:
        result = score_decision(_apply_scenario(request, scenario))
        outcomes = _outcomes(result)
        top = _top_ranked(result)
        comparisons.append(ScenarioComparison(
            scenario=scenario,
            scoring_result=result,
            alternative_comparisons=[
                AlternativeComparison(alternative.id, baseline_outcomes[alternative.id], outcomes[alternative.id])
                for alternative in request.alternatives
            ],
            ties=_ties(result),
            top_ranked_ids=top,
            top_ranked_stable=set(top) == set(baseline_top) if baseline_top else None,
            changed_bounds=tuple(
                criterion_id for criterion_id, bounds in baseline.normalization_bounds.items()
                if result.normalization_bounds[criterion_id] != bounds
            )
        ))

    return SensitivityResult(baseline, _ties(baseline), baseline_top, comparisons)
