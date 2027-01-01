from uuid import UUID
from pydantic import BaseModel
from datetime import datetime



class DocumentIndexResponse(BaseModel):
    document_id: UUID
    filename: str
    chunk_count: int
    embedding_model: str


class DocumentSummary(DocumentIndexResponse):
    created_at: datetime