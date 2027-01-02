import pytest

from evaluation.dataset import load_dataset
from evaluation.metrics import (
    hit_at_k,
    hit_rate_at_k,
    mrr_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank_at_k,
    summarize_metrics
)


@pytest.mark.parametrize("retrieved, relevant, k, expected", [
    (["x", "b", "c", "a"], ["a", "b"], 3, (1 / 3, 1 / 2, 1.0, 1 / 2)),
    (["x", "x", "b", "b", "a"], ["a", "b"], 3, (2 / 3, 1.0, 1.0, 1 / 2)),
    (["a", "a"], ["a", "a", "b"], 3, (1 / 3, 1 / 2, 1.0, 1.0)),
    (["a", "b"], ["a", "b"], 2, (1.0, 1.0, 1.0, 1.0)),
    (["x", "y", "a"], ["a"], 2, (0.0, 0.0, 0.0, 0.0)),
    ([], ["a"], 3, (0.0, 0.0, 0.0, 0.0)),
    (["a"], [], 3, (None, None, None, None)),
    ([], [], 3, (None, None, None, None))
])
def test_per_case_metrics(retrieved, relevant, k, expected):
    assert (
        precision_at_k(retrieved, relevant, k),
        recall_at_k(retrieved, relevant, k),
        hit_at_k(retrieved, relevant, k),
        reciprocal_rank_at_k(retrieved, relevant, k)
    ) == expected


def test_metrics_preserve_input_order_and_values():
    retrieved = ["x", "x", "a", "b"]
    relevant = ["a", "b", "a"]

    assert precision_at_k(retrieved, relevant, 2) == 1 / 2
    assert recall_at_k(retrieved, relevant, 2) == 1 / 2
    assert hit_at_k(retrieved, relevant, 2) == 1.0
    assert reciprocal_rank_at_k(retrieved, relevant, 2) == 1 / 2

    assert retrieved == ["x", "x", "a", "b"]
    assert relevant == ["a", "b", "a"]


@pytest.mark.parametrize("metric", [
    precision_at_k, recall_at_k, hit_at_k, reciprocal_rank_at_k
])
@pytest.mark.parametrize("k", [0, -1, 1.5, True, "2"])
def test_invalid_k(metric, k):
    with pytest.raises(ValueError, match="positive integer"):
        metric([], [], k)


def test_hit_rate_and_mrr():
    rankings = [
        (["x", "x", "a"], ["a"]),
        (["x", "y", "b"], ["b"]),
        (["c"], ["c"]),
        (["a"], [])
    ]

    assert hit_rate_at_k(rankings, 2) == 2 / 3
    assert mrr_at_k(rankings, 2) == 1 / 2


@pytest.mark.parametrize("rankings", [[], [(["a"], []), ([], [])]])
def test_aggregate_metrics_without_labels(rankings):
    assert hit_rate_at_k(rankings, 3) is None
    assert mrr_at_k(rankings, 3) is None


@pytest.mark.parametrize("metric", [hit_rate_at_k, mrr_at_k])
@pytest.mark.parametrize("k", [0, -1, 1.5, True])
def test_aggregate_invalid_k(metric, k):
    with pytest.raises(ValueError, match="positive integer"):
        metric([], k)


def test_summary_uses_dataset_document_labels():
    dataset = load_dataset()
    ids = {"eval-04", "eval-07", "eval-10", "eval-13"}
    cases = [case for case in dataset.cases if case.id in ids]
    product = "samples/harborline-product-spec.md"
    architecture = "samples/harborline-architecture-spec.md"
    api = "samples/harborline-api-spec.md"
    guidelines = "knowledge/architecture-guidelines.md"
    rankings = {
        "eval-04": [api, api, architecture, product],
        "eval-07": [],
        "eval-10": [product, api],
        "eval-13": [guidelines]
    }

    summary = summarize_metrics(cases, rankings, 2)

    assert summary.k == 2
    assert summary.scored_case_count == 3
    assert summary.cases_without_relevance == ("eval-13",)
    assert summary.precision_at_k == 1 / 2
    assert summary.recall_at_k == 1 / 2
    assert summary.hit_rate_at_k == 2 / 3
    assert summary.mrr_at_k == 1 / 2


def test_summary_without_labels():
    dataset = load_dataset()
    cases = [case for case in dataset.cases if not case.relevant_sources]
    rankings = {case.id: [] for case in cases}

    summary = summarize_metrics(cases, rankings, 3)

    assert summary.scored_case_count == 0
    assert summary.cases_without_relevance == ("eval-13", "eval-14", "eval-15")
    assert summary.precision_at_k is None
    assert summary.recall_at_k is None
    assert summary.hit_rate_at_k is None
    assert summary.mrr_at_k is None


def test_summary_empty_cases():
    summary = summarize_metrics([], {}, 3)

    assert summary.scored_case_count == 0
    assert summary.cases_without_relevance == ()
    assert summary.precision_at_k is None
    assert summary.recall_at_k is None
    assert summary.hit_rate_at_k is None
    assert summary.mrr_at_k is None


def test_summary_requires_ranking_for_each_case():
    case = load_dataset().cases[0]

    with pytest.raises(KeyError, match=case.id):
        summarize_metrics([case], {}, 3)


def test_summary_invalid_k():
    with pytest.raises(ValueError, match="positive integer"):
        summarize_metrics([], {}, 0)
