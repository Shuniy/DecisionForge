import re

from typing import Literal

from app.rag.document import (
    IngestedDocument,
    DocumentChunk
)


def split_fixed(
    text: str,
    chunk_size: int,
    overlap: int
) -> list[str]:

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end]

        if chunk.strip():
            chunks.append(chunk)

        if end == len(text):
            break

        start = end - overlap

    return chunks


def split_paragraphs(
    text: str,
    chunk_size: int
) -> list[str]:

    chunks = []
    current = ""

    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()

        if not paragraph:
            continue

        if len(paragraph) > chunk_size:
            if current:
                chunks.append(current)
                current = ""

            chunks.extend(
                split_fixed(paragraph, chunk_size, 0)
            )
            continue

        candidate = (
            f"{current}\n\n{paragraph}"
            if current else paragraph
        )

        if len(candidate) > chunk_size:
            chunks.append(current)
            current = paragraph
        else:
            current = candidate

    if current:
        chunks.append(current)

    return chunks


def chunk_document(
    document: IngestedDocument,
    chunk_size: int = 800,
    overlap: int = 0,
    strategy: Literal["fixed", "paragraph"] = "fixed"
) -> list[DocumentChunk]:

    if chunk_size <= 0 or not 0 <= overlap < chunk_size:
        raise ValueError("Invalid chunk size or overlap.")

    if strategy not in ("fixed", "paragraph"):
        raise ValueError("Unsupported chunking strategy.")

    if strategy == "paragraph" and overlap:
        raise ValueError(
            "Paragraph chunking does not use overlap."
        )

    chunks = []

    for section in document.sections:
        if strategy == "paragraph":
            parts = split_paragraphs(
                section.text, chunk_size
            )
        else:
            parts = split_fixed(
                section.text, chunk_size, overlap
            )

        for part in parts:
            chunks.append(
                DocumentChunk(
                    filename=document.filename,
                    page_number=section.page_number,
                    chunk_index=len(chunks),
                    text=part
                )
            )

    return chunks