from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile
)

import psycopg

from app.dependencies import get_document_repository
from app.rag.repository import PostgresDocumentRepository
from app.schemas.document import DocumentSummary

from app.access import require_document_upload_access
from app.dependencies import get_document_indexing_service
from app.rag.ingestion import MAX_FILE_BYTES
from app.rag.indexing import (
    DocumentIndexingService,
    DocumentIndexingError
)
from app.schemas.document import DocumentIndexResponse


router = APIRouter()


@router.post(
    "/documents",
    response_model=DocumentIndexResponse,
    status_code=201,
    dependencies=[Depends(require_document_upload_access)]
)
def upload_document(
    file: UploadFile = File(...),
    service: DocumentIndexingService = Depends(
        get_document_indexing_service
    )
):

    content = file.file.read(MAX_FILE_BYTES + 1)

    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 10 MiB limit."
        )

    try:
        return service.index_document(
            file.filename or "",
            content
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except DocumentIndexingError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc)
        ) from exc


@router.get(
    "/documents",
    response_model=list[DocumentSummary],
    dependencies=[Depends(require_document_upload_access)]
)
def list_documents(
    repository: PostgresDocumentRepository = Depends(
        get_document_repository
    )
):

    try:
        return repository.list_documents()

    except psycopg.Error as exc:
        raise HTTPException(
            status_code=503,
            detail="Knowledge database is unavailable."
        ) from exc