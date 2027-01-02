from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


DATASET_PATH = Path(__file__).with_name("dataset.json")
CORPUS_ROOT = Path(__file__).resolve().parents[2] / "docs"
NonEmptyText = Annotated[str, Field(min_length=1)]


class Evidence(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    source: NonEmptyText
    passage: NonEmptyText


class EvaluationCase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    id: NonEmptyText
    question: NonEmptyText
    category: Literal["answerable", "ambiguous", "unanswerable"]
    expected_behavior: Literal["answer", "clarify", "abstain"]
    expected_response: NonEmptyText
    evidence: list[Evidence]

    @property
    def relevant_sources(self) -> list[str]:
        return list(dict.fromkeys(item.source for item in self.evidence))

    @model_validator(mode="after")
    def validate_category(self) -> "EvaluationCase":
        behaviors = {
            "answerable": "answer",
            "ambiguous": "clarify",
            "unanswerable": "abstain"
        }

        if self.expected_behavior != behaviors[self.category]:
            raise ValueError("Expected behavior must match the case category.")

        if self.category == "unanswerable":
            if self.evidence:
                raise ValueError("Unanswerable cases must have no relevant evidence.")
        elif not self.evidence:
            raise ValueError("Answerable and ambiguous cases require evidence.")

        return self


class EvaluationDataset(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    corpus: list[NonEmptyText] = Field(min_length=1)
    cases: list[EvaluationCase] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_references(self) -> "EvaluationDataset":
        sources = set(self.corpus)
        if len(sources) != len(self.corpus):
            raise ValueError("Corpus paths must be unique.")

        ids = {case.id for case in self.cases}
        if len(ids) != len(self.cases):
            raise ValueError("Case IDs must be unique.")

        for case in self.cases:
            unknown_sources = set(case.relevant_sources) - sources
            if unknown_sources:
                raise ValueError(f"Case {case.id} references sources outside the corpus.")

        return self


def load_dataset(
    path: Path = DATASET_PATH,
    corpus_root: Path = CORPUS_ROOT
) -> EvaluationDataset:
    dataset = EvaluationDataset.model_validate_json(path.read_text(encoding="utf-8"))
    root = corpus_root.resolve()
    source_texts: dict[str, str] = {}

    for source in dataset.corpus:
        relative = Path(source)
        file_path = (root / relative).resolve()

        if (
            relative.is_absolute()
            or ".." in relative.parts
            or relative.as_posix() != source
            or not file_path.is_relative_to(root)
        ):
            raise ValueError(f"Invalid corpus-relative path: {source}")

        if not file_path.is_file():
            raise ValueError(f"Corpus file does not exist: {source}")

        source_texts[source] = file_path.read_text(encoding="utf-8")

    for case in dataset.cases:
        for item in case.evidence:
            if item.passage not in source_texts[item.source]:
                raise ValueError(f"Case {case.id} passage not found in {item.source}.")

    return dataset
