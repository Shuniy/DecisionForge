from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.rag.document import (
    DocumentSection,
    IngestedDocument
)


MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 100
MAX_TEXT_CHARS = 500_000


def extract_pdf(content: bytes) -> list[DocumentSection]:
    try:
        reader = PdfReader(BytesIO(content))

        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")

        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValueError("PDF exceeds the page limit.")

        sections = []
        total_chars = 0

        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            total_chars += len(text)

            if total_chars > MAX_TEXT_CHARS:
                raise ValueError("Extracted text exceeds the limit.")

            if text:
                sections.append(DocumentSection(text, number))

        return sections

    except PyPdfError as exc:
        raise ValueError("Could not read the PDF.") from exc


def ingest_document(
    filename: str,
    content: bytes
) -> IngestedDocument:

    filename = Path(filename).name
    suffix = Path(filename).suffix.lower()

    if not content or len(content) > MAX_FILE_BYTES:
        raise ValueError("File must be non-empty and at most 10 MiB.")

    if suffix == ".pdf":
        sections = extract_pdf(content)

    elif suffix in (".txt", ".md"):
        try:
            text = content.decode("utf-8-sig").strip()

        except UnicodeDecodeError as exc:
            raise ValueError("Text files must use UTF-8.") from exc

        if len(text) > MAX_TEXT_CHARS:
            raise ValueError("Extracted text exceeds the limit.")

        sections = [DocumentSection(text)] if text else []

    else:
        raise ValueError("Unsupported file format.")

    if not sections:
        raise ValueError("Document contains no extractable text.")

    return IngestedDocument(filename, sections)