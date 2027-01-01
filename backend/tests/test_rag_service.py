import json
import pytest
import psycopg

from uuid import uuid4
from unittest.mock import Mock

from app.rag.document import DocumentChunk
from app.rag.retrieval import RetrievedChunk
from app.rag.service import RAGService, RAGError
from app.schemas.recommendation import RecommendationRequest


def make_provider():
    provider = Mock()
    provider.model_id = "mock:test"
    provider.embed.return_value = [
        [1.0] + [0.0] * 767
    ]
    return provider


def test_rag_prompt():
    repository = Mock()

    repository.search.return_value = [
        RetrievedChunk(
            document_id=uuid4(),
            chunk=DocumentChunk(
                "architecture.pdf",
                2,
                0,
                "PostgreSQL supports relational data."
            ),
            similarity=0.9
        )
    ]

    service = RAGService(
        make_provider(),
        repository
    )

    prompt = json.loads(
        service.build_prompt(
            RecommendationRequest(
                requirements="Which database should I use?"
            )
        )
    )

    evidence = prompt["retrieved_evidence"][0]

    assert evidence["filename"] == "architecture.pdf"
    assert evidence["page_number"] == 2
    assert evidence["source_id"] == "S1"
    assert "PostgreSQL" in evidence["text"]


def test_empty_retrieval():
    repository = Mock()
    repository.search.return_value = []

    service = RAGService(make_provider(), repository)

    prompt = json.loads(
        service.build_prompt(
            RecommendationRequest(
                requirements="Which database should I use?"
            )
        )
    )

    assert prompt["retrieved_evidence"] == []


def test_retrieval_failure():
    repository = Mock()
    repository.search.side_effect = psycopg.OperationalError()

    service = RAGService(make_provider(), repository)

    with pytest.raises(RAGError):
        service.build_prompt(
            RecommendationRequest(
                requirements="Which database should I use?"
            )
        )

from app.rag.service import InvalidCitationError


def test_threshold_and_citation_validation():
    repository = Mock()

    repository.search.return_value = [
        RetrievedChunk(
            document_id=uuid4(),
            chunk=DocumentChunk(
                "architecture.pdf", 2, 0, "Relevant evidence."
            ),
            similarity=0.85
        ),
        RetrievedChunk(
            document_id=uuid4(),
            chunk=DocumentChunk(
                "unrelated.pdf", 1, 0, "Unrelated evidence."
            ),
            similarity=0.15
        )
    ]

    service = RAGService(
        make_provider(),
        repository,
        min_similarity=0.45
    )

    context = service.build_context(
        RecommendationRequest(
            requirements="Which architecture should I use?"
        )
    )

    assert len(context.sources) == 1
    assert "Unrelated evidence" not in context.prompt

    citations = context.resolve_citations(["S1"])

    assert citations[0].filename == "architecture.pdf"
    assert citations[0].page_number == 2

    with pytest.raises(InvalidCitationError):
        context.resolve_citations(["S9"])