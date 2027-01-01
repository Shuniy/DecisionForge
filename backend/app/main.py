import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.health import router as health_router
from app.routes.recommendation import router as recommendation_router
import logging

from app.access import document_uploads_enabled

logging.basicConfig(level=logging.INFO)

from fastapi import Request
from fastapi.responses import JSONResponse

from app.llm.errors import LLMError
from app.usage import UsageLimitExceeded
from app.rag.service import RAGError

app = FastAPI(
    title="DecisionForge",
    version="0.1.0"
)

@app.exception_handler(LLMError)
async def handle_llm_error(
    request: Request,
    exc: LLMError
):
    status_codes = {
        "quota": 429,
        "unavailable": 503,
        "timeout": 504,
        "invalid_response": 502,
        "provider_error": 502
    }

    return JSONResponse(
        status_code=status_codes[exc.code],
        content={
            "code": exc.code,
            "detail": str(exc)
        }
    )

@app.exception_handler(RAGError)
async def handle_rag_error(
    request: Request,
    exc: RAGError
):
    return JSONResponse(
        status_code=503,
        content={
            "code": "retrieval_unavailable",
            "detail": str(exc)
        }
    )


@app.exception_handler(UsageLimitExceeded)
async def handle_usage_limit(
    request: Request,
    exc: UsageLimitExceeded
):
    return JSONResponse(
        status_code=429,
        content={"code": exc.code, "detail": str(exc)},
        headers={"Retry-After": str(exc.retry_after)}
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"]
)

app.include_router(health_router)
app.include_router(recommendation_router)

if document_uploads_enabled():
    from app.routes.documents import router as documents_router

    app.include_router(documents_router)