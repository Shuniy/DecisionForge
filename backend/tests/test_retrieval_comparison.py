from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from psycopg.conninfo import conninfo_to_dict

from app.rag.document import DocumentChunk
from app.rag.embeddings import DIMENSIONS
from app.rag.retrieval import RetrievedChunk, fuse_rankings
from evaluation.comparison import compare_case, summarize_comparison
from evaluation.corpus import create_repository, evaluation_conninfo, index_corpus
from evaluation.dataset import load_dataset


@pytest.fixture
def provider():
    provider = Mock()
    provider.model_id = "mock:test"
    provider.embed.side_effect = lambda texts, **kwargs: [
        [1.0] + [0.0] * (DIMENSIONS - 1) for _ in texts
    ]
    return provider


@pytest.fixture
def cases():
    return {case.id: case for case in load_dataset().cases}


def result(document_id, similarity, chunk_index=0):
    return RetrievedChunk(
        document_id=document_id,
        chunk=DocumentChunk("same.md", None, chunk_index, "sample text"),
        similarity=similarity
    )


def test_index_corpus_uses_manifest_and_production_indexer(provider):
    dataset = load_dataset()
    repository = Mock()
    document_ids = [uuid4() for _ in dataset.corpus]
    repository.save_document.side_effect = document_ids

    sources = index_corpus(dataset, provider, repository)

    assert [source.source for source in sources] == dataset.corpus
    assert [source.document_id for source in sources] == document_ids
    assert [source.chunk_count for source in sources] == [1, 2, 2, 2]
    assert all(source.embedding_model == provider.model_id for source in sources)
    assert all(len(source.sha256) == 64 for source in sources)
    assert provider.embed.call_count == 4
    assert repository.save_document.call_count == 4
    for call in repository.save_document.call_args_list:
        chunks = call.args[0]
        assert all(len(item.chunk.text) <= 800 for item in chunks)
        assert all(item.embedding.model_id == provider.model_id for item in chunks)


def test_evaluation_connection_is_isolated(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://example.invalid/production")
    info = conninfo_to_dict(evaluation_conninfo("test-password"))

    assert info["host"] == "127.0.0.1"
    assert info["hostaddr"] == "127.0.0.1"
    assert info["port"] == "5434"
    assert info["dbname"] == "decisionforge_evaluation"
    assert info["user"] == "decisionforge_evaluation"
    assert info["sslmode"] == "disable"

    with pytest.raises(ValueError, match="required"):
        evaluation_conninfo("")


def test_repository_creates_fresh_schema_and_uses_existing_migrations(monkeypatch):
    base = MagicMock()
    base.__enter__.return_value.execute.return_value.fetchone.return_value = ("17",)
    scoped = MagicMock()
    connect = Mock(side_effect=[base, scoped, base, scoped])
    monkeypatch.setattr("evaluation.corpus.psycopg.connect", connect)

    repository, schema, version = create_repository("test-password")
    _, second_schema, _ = create_repository("test-password")

    assert version == "17"
    assert schema.startswith("evaluation_")
    assert schema != second_schema
    assert conninfo_to_dict(repository.database_url)["options"] == (
        f"-csearch_path={schema},public"
    )
    assert conninfo_to_dict(connect.call_args_list[0].args[0])["options"] == "-csearch_path=public"
    assert "CREATE SCHEMA" in base.__enter__.return_value.execute.call_args_list[2].args[0].as_string()
    migrations = scoped.__enter__.return_value.execute.call_args_list
    assert "CREATE TABLE IF NOT EXISTS documents" in migrations[0].args[0]
    assert "CREATE INDEX IF NOT EXISTS idx_chunks_fulltext" in migrations[1].args[0]


def test_comparison_reuses_embedding_and_applies_policies(provider, cases):
    case = cases["eval-04"]
    product, architecture, api = uuid4(), uuid4(), uuid4()
    paths = {
        product: "samples/harborline-product-spec.md",
        architecture: "samples/harborline-architecture-spec.md",
        api: "samples/harborline-api-spec.md"
    }
    a = result(product, 0.8)
    b = result(api, 0.7)
    c = result(product, 0.6, chunk_index=1)
    d = result(architecture, 0.4)
    semantic = [a, b, c, d]
    keyword = [d, a, b]
    repository = Mock()
    repository.search.return_value = semantic
    repository.search_keywords.return_value = keyword

    record = compare_case(case, provider, repository, paths)
    provider.embed.assert_called_once_with([case.question], is_query=True)
    repository.search.assert_called_once()
    repository.search_keywords.assert_called_once()
    vector, budget = repository.search.call_args.args
    assert budget == 10
    assert repository.search_keywords.call_args.args[0] == case.question
    assert repository.search_keywords.call_args.args[1] is vector
    assert repository.search_keywords.call_args.args[2] == 10

    strategies = record["strategies"]
    assert strategies["semantic"]["unfiltered"]["top_documents"] == [
        paths[product], paths[api], paths[architecture]
    ]
    assert strategies["semantic"]["unfiltered"]["metrics"]["recall_at_k"] == 1.0
    assert strategies["semantic"]["eligible"]["metrics"]["recall_at_k"] == 0.5
    assert strategies["semantic"]["eligible"]["top_documents"] == [paths[product], paths[api]]
    assert strategies["keyword"]["unfiltered"]["ranking"][0]["cosine_similarity"] == 0.4
    assert strategies["keyword"]["eligible"]["top_documents"] == [paths[product], paths[api]]

    for view, expected in [
        ("unfiltered", fuse_rankings([semantic, keyword], top_k=10)),
        ("eligible", fuse_rankings([semantic, keyword], top_k=3, min_similarity=0.45))
    ]:
        assert strategies["hybrid"][view]["ranking"] == [
            {
                "rank": rank,
                "source": paths[item.document_id],
                "document_id": str(item.document_id),
                "chunk_index": item.chunk.chunk_index,
                "page_number": None,
                "cosine_similarity": item.similarity
            }
            for rank, item in enumerate(expected, start=1)
        ]
        assert strategies["hybrid"][view]["elapsed_ms"] >= (
            strategies["semantic"]["unfiltered"]["elapsed_ms"]
            + strategies["keyword"]["unfiltered"]["elapsed_ms"]
        )


def test_embedding_failure_skips_searches(provider, cases):
    provider.embed.side_effect = ConnectionError("private details")
    repository = Mock()
    record = compare_case(cases["eval-01"], provider, repository, {})

    assert record["query_embedding"]["error"] == "ConnectionError"
    repository.search.assert_not_called()
    repository.search_keywords.assert_not_called()
    for views in record["strategies"].values():
        for view in views.values():
            assert view["error"] is not None
            assert view["metrics"] is None
            assert view["ranking"] is None


def test_search_failure_excludes_case_from_matched_comparison(provider, cases):
    case = cases["eval-01"]
    repository = Mock()
    repository.search.side_effect = ConnectionError("private details")
    repository.search_keywords.return_value = []

    record = compare_case(case, provider, repository, {})
    summary = summarize_comparison([case], [record])

    assert record["strategies"]["semantic"]["unfiltered"]["error"] == "ConnectionError"
    assert record["strategies"]["keyword"]["unfiltered"]["metrics"]["recall_at_k"] == 0.0
    assert record["strategies"]["hybrid"]["unfiltered"]["error"] == "candidate_search_failed"
    assert summary["matched_case_ids"] == []
    assert summary["excluded_case_ids"] == [case.id]
    assert summary["strategies"]["keyword"]["unfiltered"]["recall_at_k"] is None


def test_unmapped_document_is_a_failure(provider, cases):
    repository = Mock()
    repository.search.return_value = [result(uuid4(), 0.8)]
    repository.search_keywords.return_value = []
    record = compare_case(cases["eval-01"], provider, repository, {})

    assert record["strategies"]["semantic"]["unfiltered"]["error"] == "unmapped_document"
    assert record["strategies"]["semantic"]["unfiltered"]["ranking"] is None


def test_no_labels_reported_separately(provider, cases):
    document_id = uuid4()
    paths = {document_id: "knowledge/architecture-guidelines.md"}
    repository = Mock()
    repository.search.return_value = [result(document_id, 0.5)]
    repository.search_keywords.return_value = []
    selected = [cases["eval-01"], cases["eval-10"], cases["eval-13"]]
    records = [compare_case(case, provider, repository, paths) for case in selected]
    summary = summarize_comparison(selected, records)["strategies"]["semantic"]["unfiltered"]

    assert summary["scored_case_count"] == 2
    assert summary["cases_without_relevance"] == ("eval-13",)
    assert summary["recall_at_k"] == 0.5
    assert summary["unanswerable_with_results"] == ["eval-13"]
    assert summary["ambiguous_with_off_label_results"] == ["eval-10"]
    assert summary["ambiguous_missing_relevance"] == ["eval-10"]
