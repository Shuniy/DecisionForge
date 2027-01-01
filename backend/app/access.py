import os
from functools import lru_cache
from secrets import compare_digest
from threading import Lock

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.usage import UsageLimiter

bearer = HTTPBearer(auto_error=False)
limiter_lock = Lock()


@lru_cache(maxsize=1)
def _request_limiter() -> UsageLimiter | None:
    hosted = os.getenv("LLM_PROVIDER", "mock") == "gemini"
    limit = int(os.getenv("REQUESTS_PER_MINUTE", "3" if hosted else "0"))

    if limit == 0 and not hosted:
        return None

    return UsageLimiter(
        "rate_limit", "Too many requests. Try again later.", (limit, 60)
    )


@lru_cache(maxsize=1)
def _gemini_limiter() -> UsageLimiter:
    return UsageLimiter(
        "generation_limit", "Demo model usage limit reached. Try again later.",
        (int(os.getenv("GEMINI_GENERATIONS_PER_MINUTE", "3")), 60),
        (int(os.getenv("GEMINI_GENERATIONS_PER_DAY", "20")), 86400)
    )


def get_request_limiter() -> UsageLimiter | None:
    with limiter_lock:
        try:
            return _request_limiter()
        except ValueError as exc:
            raise HTTPException(
                status_code=503, detail="Demo request limits are invalid."
            ) from exc


def get_gemini_limiter() -> UsageLimiter:
    with limiter_lock:
        try:
            return _gemini_limiter()
        except ValueError as exc:
            raise HTTPException(
                status_code=503, detail="Demo generation limits are invalid."
            ) from exc


def require_recommendation_access(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer)
) -> None:
    expected = os.getenv("DEMO_ACCESS_TOKEN", "")
    hosted = os.getenv("LLM_PROVIDER", "mock") == "gemini"

    if hosted and not expected:
        raise HTTPException(
            status_code=503, detail="Demo access is not configured."
        )

    if expected and (
        credentials is None or not compare_digest(
            credentials.credentials.encode(), expected.encode()
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Enter a valid demo access token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    limiter = get_request_limiter()
    if limiter is not None:
        limiter.acquire()

def document_uploads_enabled() -> bool:
    return (
        os.getenv(
            "DOCUMENT_UPLOAD_ENABLED", "false"
        ).lower() == "true"
        and os.getenv(
            "RAG_ENABLED", "false"
        ).lower() == "true"
        and os.getenv("LLM_PROVIDER", "mock") == "ollama"
        and os.getenv("EMBEDDING_PROVIDER", "ollama") == "ollama"
    )


def require_document_upload_access(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer)
) -> None:

    if not document_uploads_enabled():
        raise HTTPException(
            status_code=404,
            detail="Document uploads are disabled."
        )

    expected = os.getenv("DOCUMENT_UPLOAD_TOKEN", "")

    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Document upload access is not configured."
        )

    if credentials is None or not compare_digest(
        credentials.credentials.encode(),
        expected.encode()
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid document upload token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

@lru_cache(maxsize=1)
def _gemini_embedding_limiter() -> UsageLimiter:
    return UsageLimiter(
        "embedding_limit",
        "Demo embedding usage limit reached.",
        (
            int(os.getenv(
                "GEMINI_EMBEDDINGS_PER_MINUTE", "3"
            )),
            60
        ),
        (
            int(os.getenv(
                "GEMINI_EMBEDDINGS_PER_DAY", "20"
            )),
            86400
        )
    )


def get_gemini_embedding_limiter() -> UsageLimiter:
    with limiter_lock:
        try:
            return _gemini_embedding_limiter()

        except ValueError as exc:
            raise HTTPException(
                status_code=503,
                detail="Invalid embedding limits."
            ) from exc