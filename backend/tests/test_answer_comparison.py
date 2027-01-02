import json
from copy import deepcopy
from unittest.mock import MagicMock, Mock, patch
from uuid import UUID, uuid4

import pytest
from ollama import ResponseError
from psycopg.conninfo import conninfo_to_dict

from app.llm.result import LLMResult
from app.rag.chunking import chunk_document
from app.rag.document import DocumentChunk
from app.rag.embeddings import DIMENSIONS
from app.rag.ingestion import ingest_document
from app.rag.retrieval import RetrievedChunk
from app.schemas.recommendation import RecommendationResponse
from evaluation.answer_checks import FACT_MARKERS, check_facts, pending_review
from evaluation.answer_comparison import (
    RecordedRAGService, compare_answers, run_answer, select_cases, summarize_answers
)
from evaluation.compare_answers import DEFAULT_CORPUS
from evaluation.corpus import open_corpus_snapshot
from evaluation.dataset import CORPUS_ROOT, load_dataset


@pytest.fixture
def dataset():
    return load_dataset()


@pytest.fixture
def provider():
    provider = Mock()
    provider.generate.return_value = LLMResult(
        text='{"recommendation":"PostgreSQL","reasoning":"Use relational data."}',
        provider="mock", model="test", input_tokens=23, output_tokens=7
    )
    return provider


@pytest.fixture
def embedding_provider():
    provider = Mock()
    provider.model_id = "mock:test"
    provider.embed.return_value = [[1.0] + [0.0] * (DIMENSIONS - 1)]
    return provider


def test_balanced_case_limit(dataset):
    selected = select_cases(dataset.cases, 6)
    assert [case.id for case in selected] == [
        "eval-01", "eval-10", "eval-13", "eval-02", "eval-11", "eval-14"
    ]
    assert set(case.id for case in select_cases(dataset.cases, 15)) == {
        case.id for case in dataset.cases
    }


@pytest.mark.parametrize("limit", [0, -1, 16, True, 1.5])
def test_invalid_limit(dataset, limit):
    with pytest.raises(ValueError):
        select_cases(dataset.cases, limit)


def test_fact_check_markers_and_pending_review(dataset):
    assert set(FACT_MARKERS) == {
        case.id for case in dataset.cases if case.category == "answerable"
    }
    case = next(case for case in dataset.cases if case.id == "eval-03")
    response = RecommendationResponse(
        recommendation="**12 minutes**", reasoning="8 units of one SKU."
    )
    result = check_facts(case, response)
    assert result["matched_count"] == 3
    assert all(check["matched"] for check in result["checks"])
    assert check_facts(case, None)["status"] == "unavailable"
    review = pending_review(case, with_rag=False, has_response=True)
    assert review["scores"]["correctness"] == {"status": "pending", "score": None}
    assert review["scores"]["faithfulness"]["status"] == "not_applicable"

    ambiguous = dataset.cases[9]
    unanswerable = dataset.cases[12]
    assert check_facts(ambiguous, response)["status"] == "not_applicable"
    assert pending_review(ambiguous, True, True)["scores"]["clarification"]["status"] == "pending"
    assert pending_review(unanswerable, True, True)["scores"]["abstention"]["status"] == "pending"


def test_matched_production_prompts_and_evidence(dataset, provider, embedding_provider):
    case = dataset.cases[0]
    document_id = uuid4()
    repository = Mock()
    repository.search.return_value = [
        RetrievedChunk(document_id, DocumentChunk("guidelines.md", None, 0, "PostgreSQL."), 0.9),
        RetrievedChunk(uuid4(), DocumentChunk("low.md", None, 0, "Weak evidence."), 0.1)
    ]
    provider.generate.side_effect = [
        provider.generate.return_value,
        LLMResult(
            text='{"recommendation":"PostgreSQL","reasoning":"Use PostgreSQL.","citation_ids":["S1"]}',
            provider="mock", model="test", input_tokens=40, output_tokens=12
        )
    ]
    records = compare_answers(
        [case], provider, embedding_provider, repository,
        {document_id: "knowledge/architecture-guidelines.md"}
    )
    record = records[0]
    baseline, rag = (record["modes"][mode] for mode in ("without_rag", "semantic_rag"))

    assert provider.generate.call_count == 2
    assert provider.generate.call_args_list[0].args[1] == case.question
    rag_prompt = json.loads(provider.generate.call_args_list[1].args[1])
    assert rag_prompt["request"]["requirements"] == case.question
    assert rag_prompt["retrieved_evidence"][0]["text"] == "PostgreSQL."
    assert len(rag_prompt["retrieved_evidence"]) == 1
    assert baseline["supplied_evidence"] == []
    assert rag["supplied_evidence"][0]["source"] == "knowledge/architecture-guidelines.md"
    assert rag["supplied_evidence"][0]["excerpt"] == "PostgreSQL."
    assert len(rag["supplied_evidence"]) == 1
    assert rag["accepted_response"]["citations"][0]["source_id"] == "S1"
    assert baseline["input_tokens"] == 23
    assert rag["output_tokens"] == 12
    assert rag["structured_output_valid"] is True
    assert rag["human_review"]["scores"]["faithfulness"]["score"] is None
    embedding_provider.embed.assert_called_once_with([case.question], is_query=True)

    summary = summarize_answers(records)
    assert summary["paired_accepted_case_ids"] == [case.id]
    assert summary["modes"]["semantic_rag"]["paired_markers_matched"] == 1


def test_invalid_schema_keeps_raw_output_and_tokens(dataset, provider):
    provider.generate.return_value.text = "not json"
    result = run_answer(dataset.cases[0], provider)
    assert result["status"] == "failed"
    assert result["error"] == "invalid_response"
    assert result["structured_output_valid"] is False
    assert result["raw_response"] == "not json"
    assert result["input_tokens"] == 23
    assert result["factual_checks"]["status"] == "unavailable"
    assert result["human_review"]["status"] == "pending"


def test_schema_valid_but_unaccepted_citation(dataset, provider, embedding_provider):
    provider.generate.return_value.text = (
        '{"recommendation":"PostgreSQL","reasoning":"PostgreSQL.","citation_ids":["S9"]}'
    )
    repository = Mock()
    repository.search.return_value = []
    rag = RecordedRAGService(embedding_provider, repository)

    result = run_answer(dataset.cases[0], provider, rag, {})
    assert result["structured_output_valid"] is True
    assert result["error"] == "invalid_response"
    assert result["accepted_response"] is None
    assert result["supplied_evidence"] == []
    assert result["factual_checks"]["matched_count"] == 1


@patch("app.llm.execution.sleep")
def test_records_production_retry(mock_sleep, dataset, provider):
    provider.generate.side_effect = [
        ResponseError("temporary", status_code=503), provider.generate.return_value
    ]
    result = run_answer(dataset.cases[0], provider)
    assert result["status"] == "accepted"
    assert len(result["generation_attempts"]) == 2
    assert result["generation_attempts"][0]["error"] == "ResponseError"
    mock_sleep.assert_called_once_with(1)


def test_rag_failure_skips_generation(dataset, provider, embedding_provider):
    repository = Mock()
    repository.search.side_effect = ConnectionError()
    result = run_answer(
        dataset.cases[0], provider, RecordedRAGService(embedding_provider, repository), {}
    )
    provider.generate.assert_not_called()
    assert result["error"] == "retrieval_failed"
    assert result["structured_output_valid"] is None
    assert result["supplied_evidence"] is None
    assert result["input_tokens"] is None
    assert result["human_review"]["status"] == "unavailable"


def test_alternating_order_and_matched_failure_summary(dataset, provider, embedding_provider):
    repository = Mock()
    repository.search.return_value = []
    provider.generate.side_effect = [
        LLMResult("invalid", "mock", "test"),
        LLMResult(
            '{"recommendation":"PostgreSQL","reasoning":"PostgreSQL.","citation_ids":[]}',
            "mock", "test", input_tokens=40, output_tokens=12
        ),
        LLMResult(
            '{"recommendation":"Clarify","reasoning":"Which period?","citation_ids":[]}',
            "mock", "test", input_tokens=40, output_tokens=12
        ),
        LLMResult(
            '{"recommendation":"Clarify","reasoning":"Which period?"}',
            "mock", "test", input_tokens=20, output_tokens=8
        )
    ]
    cases = select_cases(dataset.cases, 2)

    records = compare_answers(cases, provider, embedding_provider, repository, {})
    summary = summarize_answers(records)

    assert records[0]["mode_order"] == ("without_rag", "semantic_rag")
    assert records[1]["mode_order"] == ("semantic_rag", "without_rag")
    assert summary["paired_accepted_case_ids"] == [cases[1].id]
    assert summary["paired_factual_case_ids"] == []
    assert summary["modes"]["without_rag"]["failures"] == {cases[0].id: "invalid_response"}
    assert summary["modes"]["semantic_rag"]["accepted_count"] == 2
    assert summary["modes"]["semantic_rag"]["paired_markers_total"] == 0


def test_snapshot_read_only_and_verified(monkeypatch, dataset):
    snapshot = json.loads(DEFAULT_CORPUS.read_text())
    config = snapshot["configuration"]
    rows = []
    for entry in snapshot["corpus"]:
        path = CORPUS_ROOT / entry["source"]
        document = ingest_document(path.name, path.read_bytes())
        rows.extend(
            (
                UUID(entry["document_id"]), document.filename, chunk.chunk_index,
                chunk.page_number, chunk.text, config["embedding_model_id"], DIMENSIONS
            )
            for chunk in chunk_document(document, chunk_size=800, overlap=100)
        )

    context = MagicMock()
    conn = context.__enter__.return_value
    conn.execute.return_value.fetchone.return_value = (config["schema"],)
    conn.execute.return_value.fetchall.return_value = rows
    monkeypatch.setattr("evaluation.corpus.psycopg.connect", Mock(return_value=context))

    repository, paths = open_corpus_snapshot(
        "test-password", dataset, snapshot,
        config["embedding_model_id"], config["embedding_model_digest"]
    )
    assert set(paths.values()) == set(dataset.corpus)
    assert "default_transaction_read_only=on" in conninfo_to_dict(repository.database_url)["options"]

    conn.execute.return_value.fetchall.return_value = rows[:-1]
    with pytest.raises(ValueError, match="Indexed evaluation rows"):
        open_corpus_snapshot(
            "test-password", dataset, snapshot,
            config["embedding_model_id"], config["embedding_model_digest"]
        )

    invalid = deepcopy(snapshot)
    invalid["configuration"]["schema"] = "public"
    with pytest.raises(ValueError, match="Invalid evaluation schema"):
        open_corpus_snapshot(
            "test-password", dataset, invalid,
            config["embedding_model_id"], config["embedding_model_digest"]
        )

    with pytest.raises(ValueError, match="embedding model"):
        open_corpus_snapshot("test-password", dataset, snapshot, config["embedding_model_id"], "other")
