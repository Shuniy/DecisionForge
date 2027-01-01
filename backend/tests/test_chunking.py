import pytest

from app.rag.document import (
    DocumentSection,
    IngestedDocument
)
from app.rag.chunking import chunk_document


def make_document(text):
    return IngestedDocument(
        filename="sample.txt",
        sections=[DocumentSection(text)]
    )


def test_fixed_chunking():
    chunks = chunk_document(
        make_document("abcdefghij"),
        chunk_size=4
    )

    assert [c.text for c in chunks] == [
        "abcd", "efgh", "ij"
    ]


def test_overlapping_chunks():
    chunks = chunk_document(
        make_document("abcdefghij"),
        chunk_size=4,
        overlap=2
    )

    assert [c.text for c in chunks] == [
        "abcd", "cdef", "efgh", "ghij"
    ]


def test_paragraph_chunking():
    chunks = chunk_document(
        make_document("abc\n\ndef\n\nghi"),
        chunk_size=8,
        strategy="paragraph"
    )

    assert [c.text for c in chunks] == [
        "abc\n\ndef", "ghi"
    ]


def test_source_metadata():
    document = IngestedDocument(
        filename="architecture.pdf",
        sections=[
            DocumentSection("First page", 1),
            DocumentSection("Second page", 2)
        ]
    )

    chunks = chunk_document(document)

    assert chunks[0].filename == "architecture.pdf"
    assert chunks[0].page_number == 1
    assert chunks[1].page_number == 2
    assert chunks[1].chunk_index == 1


@pytest.mark.parametrize("size, overlap", [
    (0, 0),
    (100, 100),
    (100, -1)
])
def test_invalid_configuration(size, overlap):
    with pytest.raises(ValueError):
        chunk_document(
            make_document("Sample text"),
            chunk_size=size,
            overlap=overlap
        )