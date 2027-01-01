from uuid import UUID
from pydantic import BaseModel


class DocumentIndexResponse(BaseModel):
    document_id: UUID
    filename: str
    chunk_count: int
    embedding_model: str