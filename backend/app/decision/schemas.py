from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$", max_length=64)]
NonEmptyText = Annotated[str, Field(min_length=1)]
FiniteNumber = Annotated[float, Field(strict=True, allow_inf_nan=False)]
Weight = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
OptimisationDirection = Literal["minimize", "maximize"]


def _unique_ids(ids: list[str], label: str) -> set[str]:
    unique_ids = set(ids)
    if len(unique_ids) != len(ids):
        raise ValueError(f"{label} must be unique.")
    return unique_ids


class _DecisionModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Evidence(_DecisionModel):
    id: Identifier
    source: NonEmptyText
    excerpt: NonEmptyText


class Criterion(_DecisionModel):
    id: Identifier
    name: NonEmptyText
    unit: NonEmptyText
    direction: OptimisationDirection
    weight: Weight


class CriterionValue(_DecisionModel):
    criterion_id: Identifier
    value: FiniteNumber | None
    evidence_ids: list[Identifier] = Field(default_factory=list)

    @field_validator("evidence_ids")
    @classmethod
    def validate_evidence_ids(cls, ids: list[str]) -> list[str]:
        _unique_ids(ids, "Evidence references")
        return ids


class Alternative(_DecisionModel):
    id: Identifier
    name: NonEmptyText
    description: NonEmptyText | None = None
    criterion_values: list[CriterionValue] = Field(min_length=1)

    @field_validator("criterion_values")
    @classmethod
    def validate_criterion_values(cls, values: list[CriterionValue]) -> list[CriterionValue]:
        _unique_ids([value.criterion_id for value in values], "Criterion values")
        return values


class HardConstraint(_DecisionModel):
    id: Identifier
    criterion_id: Identifier
    operator: Literal["<", "<=", "==", ">=", ">"]
    threshold: FiniteNumber


class DecisionRequest(_DecisionModel):
    requirements: NonEmptyText
    alternatives: list[Alternative] = Field(min_length=2)
    criteria: list[Criterion] = Field(min_length=1)
    constraints: list[HardConstraint] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self) -> "DecisionRequest":
        _unique_ids([alternative.id for alternative in self.alternatives], "Alternative IDs")
        criterion_ids = _unique_ids([criterion.id for criterion in self.criteria], "Criterion IDs")
        _unique_ids([constraint.id for constraint in self.constraints], "Constraint IDs")
        evidence_ids = _unique_ids([item.id for item in self.evidence], "Evidence IDs")

        if not any(criterion.weight > 0 for criterion in self.criteria):
            raise ValueError("At least one criterion must have a positive weight.")

        for constraint in self.constraints:
            if constraint.criterion_id not in criterion_ids:
                raise ValueError(f"Constraint {constraint.id} references an unknown criterion.")

        for alternative in self.alternatives:
            value_ids = {value.criterion_id for value in alternative.criterion_values}
            if value_ids - criterion_ids:
                raise ValueError(f"Alternative {alternative.id} references unknown criteria.")
            if criterion_ids - value_ids:
                missing = ", ".join(sorted(criterion_ids - value_ids))
                raise ValueError(
                    f"Alternative {alternative.id} is missing criterion values for {missing}. "
                    "Use null for unknown values."
                )

            for value in alternative.criterion_values:
                if set(value.evidence_ids) - evidence_ids:
                    raise ValueError(
                        f"Alternative {alternative.id}, criterion {value.criterion_id} "
                        "references unknown evidence."
                    )

        return self

    @property
    def missing_criterion_values(self) -> list[tuple[str, str]]:
        """Identify unknown values by (alternative ID, criterion ID)."""
        return [
            (alternative.id, value.criterion_id)
            for alternative in self.alternatives
            for value in alternative.criterion_values
            if value.value is None
        ]
