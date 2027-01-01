from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentSection:
    text: str
    page_number: int | None = None


@dataclass(frozen=True)
class IngestedDocument:
    filename: str
    sections: list[DocumentSection]

@dataclass(frozen=True)
class DocumentChunk:
    filename: str
    page_number: int | None
    chunk_index: int
    text: str