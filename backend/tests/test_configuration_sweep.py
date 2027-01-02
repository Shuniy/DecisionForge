from dataclasses import asdict, replace
import json
from unittest.mock import Mock
from uuid import uuid4

import pytest
from psycopg.conninfo import conninfo_to_dict

from app.rag.document import DocumentChunk
from app.rag.embeddings import DIMENSIONS, EmbeddingVector
from app.rag.retrieval import RetrievedChunk, fuse_rankings
from evaluation.configuration import (
    Configuration, configurations, evaluate_configuration,
    recommend_configuration, retrieve_configured, summarize_configurations
)
from evaluation.corpus import IndexedSource, evaluation_conninfo
from evaluation.dataset import load_dataset
from evaluation.sweep_configuration import (
    DEFAULT_CORPUS, PreparedCorpus, index_variant, prepare_corpora, run_queries
)


@pytest.fixture
def dataset():
    return load_dataset()


@pytest.fixture
def provider():
    provider = Mock()
    provider.model_id = "mock:test"
    provider.embed.side_effect = lambda texts, **kwargs: [
        [1.0] + [0.0] * (DIMENSIONS - 1) for _ in texts
    ]
    return provider


def result(document_id, similarity, text="sample", index=0):
    return RetrievedChunk(
        document_id, DocumentChunk("source.md", None, index, text), similarity
    )


def test_sweep_changes_one_parameter_relative_to_each_control():
    configs = configurations()
    by_name = {config.name: config for config in configs}
    baseline = by_name["baseline"]
    assert (baseline.strategy, baseline.chunk_size, baseline.overlap) == ("hybrid", 800, 100)
    assert (baseline.top_k, baseline.candidate_k, baseline.min_similarity) == (3, 10, 0.45)
    assert len(configs) == 13
    assert len({config.chunk_key for config in configs}) == 6
    for config in configs[1:]:
        control = asdict(by_name[config.control])
        changes = {
            field for field, value in asdict(config).items()
            if field not in ("name", "control") and value != control[field]
        }
        assert len(changes) == 1
    assert by_name["paragraph"].control == "overlap_0"


@pytest.mark.parametrize("changes", [
    {"chunk_size": 0},
    {"overlap": 800},
    {"chunk_strategy": "paragraph"},
    {"top_k": 11},
    {"candidate_k": 2},
    {"min_similarity": 1.5},
    {"strategy": "invalid"}
])
def test_invalid_configuration(changes):
    with pytest.raises(ValueError):
        replace(Configuration("test"), **changes)


def test_hybrid_uses_configured_candidate_budget_and_threshold(dataset):
    case = dataset.cases[0]
    vector = EmbeddingVector("mock:test", [1.0] + [0.0] * (DIMENSIONS - 1))
    repository = Mock()
    a, b, c = result(uuid4(), 0.7), result(uuid4(), 0.4), result(uuid4(), 0.6)
    semantic = [a, b, c]
    keyword = [b, c]
    repository.search.return_value = semantic
    repository.search_keywords.return_value = keyword
    config = Configuration("test", top_k=2, candidate_k=5, min_similarity=0.5)

    selected = retrieve_configured(case, config, vector, repository)

    repository.search.assert_called_once_with(vector, 5)
    repository.search_keywords.assert_called_once_with(case.question, vector, 5)
    assert selected == fuse_rankings([semantic, keyword], top_k=2, min_similarity=0.5)
    assert b not in selected


def test_semantic_uses_only_top_k_search(dataset):
    case = dataset.cases[0]
    vector = EmbeddingVector("mock:test", [1.0] + [0.0] * (DIMENSIONS - 1))
    repository = Mock()
    a, b = result(uuid4(), 0.8), result(uuid4(), 0.4)
    repository.search.return_value = [a, b]
    config = Configuration("semantic", strategy="semantic", top_k=2)

    assert retrieve_configured(case, config, vector, repository) == [a]
    repository.search.assert_called_once_with(vector, 2)
    repository.search_keywords.assert_not_called()


def test_context_cap_and_fixed_document_metric_cutoff(dataset):
    case = dataset.cases[0]
    vector = EmbeddingVector("mock:test", [1.0] + [0.0] * (DIMENSIONS - 1))
    repository = Mock()
    document_id = uuid4()
    reference = case.evidence[0]
    text = "x" * 800 + reference.passage
    repository.search.return_value = [result(document_id, 0.8, text)]
    config = Configuration("long", strategy="semantic", chunk_size=1200, top_k=2)

    record = evaluate_configuration(case, config, vector, repository, {document_id: reference.source})

    assert record["metrics"]["precision_at_k"] == 1 / 3
    assert record["metrics"]["recall_at_k"] == 1
    assert record["context"]["raw_chunk_chars"] == len(text)
    assert record["context"]["excerpt_chars"] == 800
    assert record["reference_passages"][0]["covered"] is False


def test_variant_index_uses_existing_chunker_and_model_identity(dataset, provider):
    repository = Mock()
    repository.save_document.side_effect = [uuid4() for _ in dataset.corpus]
    config = Configuration("small", chunk_size=400)

    sources = index_variant(dataset, provider, repository, config)

    assert [source.source for source in sources] == dataset.corpus
    assert sum(source.chunk_count for source in sources) > 7
    assert provider.embed.call_count == 4
    for call in repository.save_document.call_args_list:
        chunks = call.args[0]
        assert all(len(item.chunk.text) <= 400 for item in chunks)
        assert all(item.embedding.model_id == provider.model_id for item in chunks)
        for prior, current in zip(chunks, chunks[1:]):
            assert prior.chunk.text[-100:] == current.chunk.text[:100]


def test_prepare_corpora_reuses_baseline_and_each_chunk_configuration(monkeypatch, dataset, provider):
    configs = configurations()
    snapshot = json.loads(DEFAULT_CORPUS.read_text())
    baseline_repository = Mock()
    open_snapshot = Mock(return_value=(baseline_repository, {}))
    monkeypatch.setattr("evaluation.sweep_configuration.open_corpus_snapshot", open_snapshot)

    def create_schema(password):
        repository = Mock()
        repository.database_url = evaluation_conninfo(password)
        return repository, f"evaluation_{uuid4().hex}", "17"

    create = Mock(side_effect=create_schema)
    monkeypatch.setattr("evaluation.sweep_configuration.create_repository", create)
    sources = [IndexedSource(
        source=source, document_id=uuid4(), sha256="test", chunk_count=1,
        embedding_model=provider.model_id
    ) for source in dataset.corpus]
    index = Mock(return_value=sources)
    monkeypatch.setattr("evaluation.sweep_configuration.index_variant", index)

    prepared = prepare_corpora("password", dataset, provider, "digest", snapshot, configs)

    open_snapshot.assert_called_once()
    assert create.call_count == 5
    assert index.call_count == 5
    assert len(prepared) == 6
    assert prepared[configs[0].chunk_key].repository is baseline_repository
    for corpus in prepared.values():
        if not corpus.metadata["reused_snapshot"]:
            assert "default_transaction_read_only=on" in conninfo_to_dict(corpus.repository.database_url)["options"]
    assert sum(corpus.metadata["embedding_batches"] for corpus in prepared.values()) == 20


def test_queries_share_each_embedding_and_rotate_order(dataset, provider):
    subset = dataset.model_copy(update={"cases": dataset.cases[:2]})
    configs = configurations()
    selected = [configs[0], configs[-1]]
    repository = Mock()
    repository.search.return_value = []
    repository.search_keywords.return_value = []
    corpora = {selected[0].chunk_key: PreparedCorpus(repository, {}, {})}

    records = run_queries(subset, provider, selected, corpora)

    assert provider.embed.call_count == 2
    assert records[0]["configuration_order"] == ["baseline", "semantic"]
    assert records[1]["configuration_order"] == ["semantic", "baseline"]
    first_vector = repository.search.call_args_list[0].args[0]
    assert repository.search.call_args_list[1].args[0] is first_vector
    assert repository.search_keywords.call_args_list[0].args[1] is first_vector
    assert all(
        record["configurations"][config.name]["context"]["empty"]
        for record in records for config in selected
    )


def test_empty_evidence_is_scored_and_failed_case_is_excluded(dataset):
    cases = dataset.cases[:2]
    configs = [Configuration("baseline"), Configuration("semantic", strategy="semantic")]
    repository = Mock()
    repository.search.return_value = []
    repository.search_keywords.return_value = []
    vector = EmbeddingVector("mock:test", [1.0] + [0.0] * (DIMENSIONS - 1))
    records = [
        {
            "id": case.id,
            "configurations": {
                config.name: evaluate_configuration(
                    case, config, None if case.id == cases[1].id and config.name == "semantic" else vector,
                    repository, {}
                )
                for config in configs
            }
        }
        for case in cases
    ]
    summary = summarize_configurations(cases, configs, records)
    assert summary["matched_case_ids"] == [cases[0].id]
    assert summary["excluded_case_ids"] == [cases[1].id]
    assert summary["configurations"]["baseline"]["empty_evidence_rate"] == 1
    assert summary["configurations"]["baseline"]["recall_at_k"] == 0
    assert summary["configurations"]["baseline"]["incomplete_reference_case_ids"] == [cases[0].id]
    assert summary["configurations"]["semantic"]["failures"] == {
        cases[1].id: "query_embedding_failed"
    }
    assert recommend_configuration(configs, summary)["status"] == "insufficient_matched_results"


def test_recommendation_preserves_quality_and_prefers_lower_context():
    configs = [
        Configuration("baseline"),
        Configuration("small_context", top_k=2),
        Configuration("lost_passage", min_similarity=0.6)
    ]
    baseline = {
        "recall_at_k": 1.0, "mrr_at_k": 1.0, "precision_at_k": 1 / 3,
        "reference_passage_coverage": 1.0, "labelled_empty_case_ids": [],
        "unanswerable_with_evidence": ["eval-13"], "mean_context_chars": 1000
    }
    summary = {
        "excluded_case_ids": [],
        "configurations": {
            "baseline": baseline,
            "small_context": {**baseline, "mean_context_chars": 500},
            "lost_passage": {**baseline, "reference_passage_coverage": 0.5, "mean_context_chars": 100}
        }
    }
    recommendation = recommend_configuration(configs, summary)
    assert recommendation["name"] == "small_context"
    assert recommendation["eligible_configurations"] == ["baseline", "small_context"]
    assert recommendation["current_contract_candidate"] == "baseline"
