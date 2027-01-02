import json
from collections import Counter

import pytest
from pydantic import ValidationError

from evaluation.dataset import load_dataset


@pytest.fixture
def corpus_root(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "source.md").write_text("PostgreSQL supports transactions.")
    return root


@pytest.fixture
def payload():
    return {
        "corpus": ["source.md"],
        "cases": [
            {
                "id": "case-01",
                "question": "What does PostgreSQL support?",
                "category": "answerable",
                "expected_behavior": "answer",
                "expected_response": "Transactions.",
                "evidence": [
                    {
                        "source": "source.md",
                        "passage": "PostgreSQL supports transactions."
                    }
                ]
            }
        ]
    }


def write_dataset(tmp_path, payload):
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_repository_dataset(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    dataset = load_dataset()

    assert dataset.corpus == [
        "knowledge/architecture-guidelines.md",
        "samples/harborline-product-spec.md",
        "samples/harborline-api-spec.md",
        "samples/harborline-architecture-spec.md"
    ]
    assert len(dataset.cases) == 15
    assert Counter(case.category for case in dataset.cases) == {
        "answerable": 9,
        "ambiguous": 3,
        "unanswerable": 3
    }

    used_sources = {
        source for case in dataset.cases for source in case.relevant_sources
    }
    assert used_sources == set(dataset.corpus)


def test_load_valid_dataset(tmp_path, corpus_root, payload):
    payload["cases"][0]["evidence"].append({
        "source": "source.md",
        "passage": "supports transactions"
    })

    dataset = load_dataset(write_dataset(tmp_path, payload), corpus_root)

    assert dataset.cases[0].id == "case-01"
    assert dataset.cases[0].relevant_sources == ["source.md"]
    assert len(dataset.cases[0].evidence) == 2


@pytest.mark.parametrize("field", [
    "id", "question", "category", "expected_behavior",
    "expected_response", "evidence"
])
def test_missing_required_case_field(tmp_path, corpus_root, payload, field):
    del payload["cases"][0][field]

    with pytest.raises(ValidationError):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


@pytest.mark.parametrize("field, value", [
    ("id", " "),
    ("question", ""),
    ("expected_response", "\n "),
    ("category", "unknown"),
    ("expected_behavior", "guess"),
    ("evidence", [{"source": "source.md", "passage": " "}])
])
def test_invalid_case_field(tmp_path, corpus_root, payload, field, value):
    payload["cases"][0][field] = value

    with pytest.raises(ValidationError):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


@pytest.mark.parametrize("category, behavior", [
    ("answerable", "clarify"),
    ("ambiguous", "answer"),
    ("unanswerable", "answer")
])
def test_mismatched_behavior(tmp_path, corpus_root, payload, category, behavior):
    payload["cases"][0].update(category=category, expected_behavior=behavior)

    with pytest.raises(ValidationError, match="Expected behavior"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


@pytest.mark.parametrize("category, behavior", [
    ("answerable", "answer"),
    ("ambiguous", "clarify")
])
def test_missing_evidence(tmp_path, corpus_root, payload, category, behavior):
    payload["cases"][0].update(
        category=category, expected_behavior=behavior, evidence=[]
    )

    with pytest.raises(ValidationError, match="require evidence"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


def test_unanswerable_case_with_evidence(tmp_path, corpus_root, payload):
    payload["cases"][0].update(
        category="unanswerable", expected_behavior="abstain"
    )

    with pytest.raises(ValidationError, match="no relevant evidence"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


@pytest.mark.parametrize("field", ["corpus", "cases"])
def test_empty_dataset_fields(tmp_path, corpus_root, payload, field):
    payload[field] = []

    with pytest.raises(ValidationError):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


def test_duplicate_case_ids(tmp_path, corpus_root, payload):
    payload["cases"].append(payload["cases"][0])

    with pytest.raises(ValidationError, match="Case IDs must be unique"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


def test_duplicate_corpus_paths(tmp_path, corpus_root, payload):
    payload["corpus"].append("source.md")

    with pytest.raises(ValidationError, match="Corpus paths must be unique"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


def test_unknown_corpus_reference(tmp_path, corpus_root, payload):
    payload["cases"][0]["evidence"][0]["source"] = "other.md"

    with pytest.raises(ValidationError, match="outside the corpus"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


def test_missing_corpus_file(tmp_path, corpus_root, payload):
    payload["corpus"].append("missing.md")

    with pytest.raises(ValueError, match="Corpus file does not exist"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


@pytest.mark.parametrize("source", ["../outside.md", "/outside.md", "./source.md"])
def test_invalid_corpus_path(tmp_path, corpus_root, payload, source):
    payload["corpus"].append(source)

    with pytest.raises(ValueError, match="Invalid corpus-relative path"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


def test_passage_must_exist_in_declared_source(tmp_path, corpus_root, payload):
    (corpus_root / "other.md").write_text("Redis supports caching.")
    payload["corpus"].append("other.md")
    payload["cases"][0]["evidence"][0]["passage"] = "Redis supports caching."

    with pytest.raises(ValueError, match="passage not found"):
        load_dataset(write_dataset(tmp_path, payload), corpus_root)


def test_invalid_json(tmp_path, corpus_root):
    path = tmp_path / "dataset.json"
    path.write_text("{")

    with pytest.raises(ValidationError):
        load_dataset(path, corpus_root)
