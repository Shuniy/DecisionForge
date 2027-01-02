import operator
from dataclasses import dataclass
from math import fsum, isfinite
from typing import Literal

from app.decision.schemas import Criterion, DecisionRequest, OptimisationDirection


_COMPARISONS = {
    "<": operator.lt,
    "<=": operator.le,
    "==": operator.eq,
    ">=": operator.ge,
    ">": operator.gt
}


@dataclass(frozen=True)
class CriterionContribution:
    criterion_id: str
    value: float | None
    normalized_value: float | None
    normalized_weight: float
    contribution: float


@dataclass
class RankedAlternative:
    alternative_id: str
    total_score: float
    criterion_contributions: list[CriterionContribution]
    rank: int = 0


@dataclass(frozen=True)
class ExclusionReason:
    code: Literal["constraint_violation", "missing_constraint_value", "missing_weighted_value"]
    criterion_id: str
    message: str
    constraint_id: str | None = None


@dataclass(frozen=True)
class ExcludedAlternative:
    alternative_id: str
    status: Literal["infeasible", "insufficient_information"]
    reasons: list[ExclusionReason]


@dataclass(frozen=True)
class ScoringResult:
    ranked_alternatives: list[RankedAlternative]
    excluded_alternatives: list[ExcludedAlternative]
    normalized_weights: dict[str, float]
    normalization_bounds: dict[str, tuple[float, float] | None]


def _exclusion_reasons(
    request: DecisionRequest, values: dict[str, float | None]
) -> list[ExclusionReason]:
    reasons = []
    for constraint in request.constraints:
        value = values[constraint.criterion_id]
        condition = f"{constraint.criterion_id} {constraint.operator} {constraint.threshold}"
        if value is None:
            reasons.append(ExclusionReason(
                code="missing_constraint_value",
                criterion_id=constraint.criterion_id,
                constraint_id=constraint.id,
                message=f"Cannot check {condition} because the value is unknown."
            ))
        elif not _COMPARISONS[constraint.operator](value, constraint.threshold):
            reasons.append(ExclusionReason(
                code="constraint_violation",
                criterion_id=constraint.criterion_id,
                constraint_id=constraint.id,
                message=f"Required {condition}, observed {value}."
            ))

    for criterion in request.criteria:
        if criterion.weight > 0 and values[criterion.id] is None:
            reasons.append(ExclusionReason(
                code="missing_weighted_value",
                criterion_id=criterion.id,
                message=f"The positively weighted criterion {criterion.id} has an unknown value."
            ))

    return reasons


def _normalize_weights(criteria: list[Criterion]) -> dict[str, float]:
    # Scaling by the largest weight prevents overflow when summing finite weights.
    largest = max(criterion.weight for criterion in criteria)
    scaled = {criterion.id: criterion.weight / largest for criterion in criteria}
    total = fsum(scaled.values())
    return {criterion_id: weight / total for criterion_id, weight in scaled.items()}


def _normalize_value(
    value: float, bounds: tuple[float, float], direction: OptimisationDirection
) -> float:
    minimum, maximum = bounds
    if minimum == maximum:
        return 0.5

    # Opposite-sign finite extremes can have an infinite difference.
    if not isfinite(maximum - minimum):
        minimum, maximum, value = minimum / 2, maximum / 2, value / 2

    if direction == "minimize":
        return (maximum - value) / (maximum - minimum)
    return (value - minimum) / (maximum - minimum)


def score_decision(request: DecisionRequest) -> ScoringResult:
    """Rank complete, feasible alternatives using a weighted min-max score.

    Check constraints on the original values and exclude alternatives with
    unknown mandatory or positively weighted values. Use observed minima and
    maxima among rankable alternatives as bounds. Constant criteria receive
    0.5, and unknown zero-weight values remain None.
    """
    # Reuse schema validation in case a caller has edited a mutable request.
    request = DecisionRequest.model_validate(request.model_dump())

    eligible: dict[str, dict[str, float | None]] = {}
    excluded = []
    for alternative in request.alternatives:
        values = {item.criterion_id: item.value for item in alternative.criterion_values}
        reasons = _exclusion_reasons(request, values)
        if reasons:
            status = "infeasible" if any(
                reason.code == "constraint_violation" for reason in reasons
            ) else "insufficient_information"
            excluded.append(ExcludedAlternative(alternative.id, status, reasons))
        else:
            eligible[alternative.id] = values

    weights = _normalize_weights(request.criteria)
    bounds: dict[str, tuple[float, float] | None] = {}
    for criterion in request.criteria:
        observations = [values[criterion.id] for values in eligible.values()]
        known = [value for value in observations if value is not None]
        bounds[criterion.id] = (min(known), max(known)) if known else None

    ranked = []
    for alternative_id, values in eligible.items():
        contributions = []
        for criterion in request.criteria:
            value = values[criterion.id]
            criterion_bounds = bounds[criterion.id]
            normalized = None
            if value is not None and criterion_bounds is not None:
                normalized = _normalize_value(value, criterion_bounds, criterion.direction)

            weight = weights[criterion.id]
            # An unknown value can reach scoring only when its weight is zero.
            contribution = normalized * weight if normalized is not None else 0.0
            contributions.append(CriterionContribution(
                criterion.id, value, normalized, weight, contribution
            ))

        total = min(1.0, fsum(item.contribution for item in contributions))
        ranked.append(RankedAlternative(alternative_id, total, contributions))

    # Group ties at 12 decimal places without rounding the returned scores.
    ranked.sort(key=lambda item: (-round(item.total_score, 12), item.alternative_id))
    previous_score = None
    rank = 0
    for position, item in enumerate(ranked, start=1):
        score = round(item.total_score, 12)
        if score != previous_score:
            rank = position
            previous_score = score
        item.rank = rank

    return ScoringResult(ranked, excluded, weights, bounds)
