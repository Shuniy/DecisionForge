import re
from decimal import Decimal, InvalidOperation
from math import isfinite
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.decision.schemas import (
    Identifier, NonEmptyText, OptimisationDirection, _DecisionModel, _unique_ids
)


_NUMBER = r"[+-]?(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
NUMBER_TOKEN = re.compile(rf"(?<![\w.,+\-]){_NUMBER}(?![0-9]|[.,][0-9]|[eE][+-]?[0-9])")


class FactReference(_DecisionModel):
    """A verbatim quotation from the user or a current retrieved source."""

    source_id: Identifier
    quote: NonEmptyText


class NumericFact(FactReference):
    literal: NonEmptyText

    @field_validator("literal")
    @classmethod
    def validate_literal(cls, literal: str) -> str:
        if not re.fullmatch(_NUMBER, literal):
            raise ValueError("A numeric fact must be an explicit finite numeric literal.")
        try:
            exact = Decimal(literal.replace(",", ""))
            approximate = float(exact)
        except InvalidOperation as exc:
            raise ValueError("Invalid numeric literal.") from exc
        if not isfinite(approximate) or (approximate == 0 and exact != 0):
            raise ValueError("Numeric literal is outside the supported finite float range.")
        return literal

    @property
    def value(self) -> float:
        return float(self.literal.replace(",", ""))

    def has_unit(self, unit: str) -> bool:
        """Disambiguate the unit when a quote contains several numeric values."""
        quote = self.quote.casefold()
        unit = unit.casefold()
        if unit not in quote:
            return False
        numbers = list(NUMBER_TOKEN.finditer(quote))
        for token in numbers:
            if token.group() == self.literal.casefold():
                suffix = quote[token.end():]
                if suffix[:1].isalpha() and not suffix.startswith(unit):
                    # For example, "200k requests/s" is not 200 requests/s.
                    continue
                if len(numbers) == 1:
                    return True
                before = quote[:token.start()].rstrip(" :=\t")
                after = suffix.lstrip()
                if before.endswith(unit) or after.startswith(unit):
                    return True
        return False


class ExtractedWeight(NumericFact):
    source_id: Literal["user"]

    @model_validator(mode="after")
    def validate_weight(self) -> "ExtractedWeight":
        if self.value < 0:
            raise ValueError("A weight must be nonnegative.")
        tokens = list(NUMBER_TOKEN.finditer(self.quote))
        if (
            {token.group() for token in tokens} != {self.literal}
            or any(self.quote[token.end():token.end() + 1].isalpha() for token in tokens)
        ):
            raise ValueError("A weight quote must identify one explicit numeric weight.")
        return self


class DirectionPreference(FactReference):
    source_id: Literal["user"]
    direction: OptimisationDirection


class ExtractedCriterionValue(_DecisionModel):
    criterion_id: Identifier
    measurement: NumericFact | None


class ExtractedAlternative(_DecisionModel):
    id: Identifier
    name: NonEmptyText
    reference: FactReference | None
    suggested_description: NonEmptyText | None = None
    criterion_values: list[ExtractedCriterionValue]

    @field_validator("criterion_values")
    @classmethod
    def validate_value_ids(cls, values: list[ExtractedCriterionValue]) -> list[ExtractedCriterionValue]:
        _unique_ids([value.criterion_id for value in values], "Criterion values")
        return values


class ExtractedCriterion(_DecisionModel):
    id: Identifier
    name: NonEmptyText
    reference: FactReference | None
    unit: NonEmptyText | None
    direction: DirectionPreference | None
    weight: ExtractedWeight | None


class ExtractedConstraint(_DecisionModel):
    id: Identifier
    reference: FactReference
    criterion_id: Identifier | None
    operator: Literal["<", "<=", "==", ">=", ">"] | None
    threshold: NumericFact | None


class DecisionExtraction(_DecisionModel):
    requirements: list[FactReference]
    alternatives: list[ExtractedAlternative]
    criteria: list[ExtractedCriterion]
    constraints: list[ExtractedConstraint]
    suggestions: list[NonEmptyText] = Field(default_factory=list)
    clarification_questions: list[NonEmptyText] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_extraction(self) -> "DecisionExtraction":
        _unique_ids([item.id for item in self.alternatives], "Alternative IDs")
        criterion_ids = _unique_ids([item.id for item in self.criteria], "Criterion IDs")
        _unique_ids([item.id for item in self.constraints], "Constraint IDs")
        criteria = {item.id: item for item in self.criteria}

        for alternative in self.alternatives:
            if (
                alternative.reference is not None
                and alternative.name.casefold() not in alternative.reference.quote.casefold()
            ):
                raise ValueError("A sourced alternative name must occur in its quote.")
            for value in alternative.criterion_values:
                if value.criterion_id not in criterion_ids:
                    raise ValueError("An alternative references an unknown criterion.")
                if value.measurement is not None:
                    quote = value.measurement.quote.casefold()
                    unit = criteria[value.criterion_id].unit
                    if alternative.name.casefold() not in quote:
                        raise ValueError("A measurement quote must identify its alternative.")
                    if unit is not None and not value.measurement.has_unit(unit):
                        raise ValueError("A measurement quote must identify its criterion unit.")

        for criterion in self.criteria:
            if criterion.reference is not None:
                quote = criterion.reference.quote.casefold()
                if criterion.name.casefold() not in quote:
                    raise ValueError("A sourced criterion name must occur in its quote.")
                if criterion.unit is not None and criterion.unit.casefold() not in quote:
                    raise ValueError("A sourced criterion unit must occur in its quote.")
            for preference in (criterion.direction, criterion.weight):
                if preference is not None and criterion.name.casefold() not in preference.quote.casefold():
                    raise ValueError("A preference quote must identify its criterion.")

        for constraint in self.constraints:
            if constraint.criterion_id is not None:
                if constraint.criterion_id not in criterion_ids:
                    raise ValueError("A constraint references an unknown criterion.")
                unit = criteria[constraint.criterion_id].unit
                if (
                    constraint.threshold is not None and unit is not None
                    and not constraint.threshold.has_unit(unit)
                ):
                    raise ValueError("A constraint threshold quote must identify its criterion unit.")

        # Free-form model suggestions have no factual numeric provenance.
        proposed_text = [*self.suggestions, *self.clarification_questions]
        for alternative in self.alternatives:
            if alternative.suggested_description is not None:
                proposed_text.append(alternative.suggested_description)
            if alternative.reference is None:
                proposed_text.append(alternative.name)
        for criterion in self.criteria:
            if criterion.reference is None:
                proposed_text.append(criterion.name)
                if criterion.unit is not None:
                    proposed_text.append(criterion.unit)
        if any(NUMBER_TOKEN.search(item) or re.search(r"\[S[0-9]+\]", item) for item in proposed_text):
            raise ValueError("Model suggestions and questions must omit numeric literals and citations.")

        return self

    def fact_references(self) -> list[FactReference]:
        references = list(self.requirements)
        for alternative in self.alternatives:
            if alternative.reference is not None:
                references.append(alternative.reference)
            references.extend(
                value.measurement for value in alternative.criterion_values
                if value.measurement is not None
            )
        for criterion in self.criteria:
            for reference in (criterion.reference, criterion.direction, criterion.weight):
                if reference is not None:
                    references.append(reference)
        for constraint in self.constraints:
            references.append(constraint.reference)
            if constraint.threshold is not None:
                references.append(constraint.threshold)
        return references
