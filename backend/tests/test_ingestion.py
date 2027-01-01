import pytest

from unittest.mock import Mock, patch

from app.rag.ingestion import (
    ingest_document,
    MAX_FILE_BYTES
)


@pytest.mark.parametrize("filename", [
    "architecture.txt",
    "architecture.md"
])
def test_text_ingestion(filename):
    document = ingest_document(
        filename,
        b"Use PostgreSQL for relational data."
    )

    assert document.filename == filename
    assert len(document.sections) == 1
    assert document.sections[0].text == (
        "Use PostgreSQL for relational data."
    )


@patch("app.rag.ingestion.PdfReader")
def test_pdf_ingestion(mock_reader):
    first_page = Mock()
    first_page.extract_text.return_value = "First page"

    second_page = Mock()
    second_page.extract_text.return_value = "Second page"

    mock_reader.return_value.is_encrypted = False
    mock_reader.return_value.pages = [
        first_page,
        second_page
    ]

    document = ingest_document(
        "architecture.pdf",
        b"sample pdf"
    )

    assert len(document.sections) == 2
    assert document.sections[0].page_number == 1
    assert document.sections[1].page_number == 2
    assert document.sections[1].text == "Second page"


@pytest.mark.parametrize("filename, content", [
    ("document.exe", b"Invalid file"),
    ("empty.txt", b""),
    ("blank.md", b"   "),
    ("invalid.txt", b"\xff"),
    ("malformed.pdf", b"Invalid PDF")
])
def test_invalid_document(filename, content):
    with pytest.raises(ValueError):
        ingest_document(filename, content)


def test_file_size_limit():
    content = b"a" * (MAX_FILE_BYTES + 1)

    with pytest.raises(ValueError):
        ingest_document("large.txt", content)