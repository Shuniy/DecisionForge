import logging
from time import sleep

import httpx
from google.genai.errors import APIError
from ollama import ResponseError

from app.llm.errors import LLMError
from app.llm.provider import LLMProvider
from app.llm.result import LLMResult
from app.usage import UsageLimiter

from google.genai._interactions_errors import (
    APIStatusError as InteractionStatusError,
    APITimeoutError as InteractionTimeoutError,
    APIConnectionError as InteractionConnectionError,
    APIError as InteractionAPIError,
)

logger = logging.getLogger(__name__)


def translate_status(status: int) -> LLMError:
    if status == 429:
        return LLMError("quota")

    if status in (408, 504):
        return LLMError("timeout")

    if status in (500, 502, 503):
        return LLMError("unavailable")

    return LLMError("provider_error")


def generate_once(
    provider: LLMProvider,
    instructions: str,
    prompt: str,
    response_schema: dict | None = None,
    generation_limiter: UsageLimiter | None = None
) -> LLMResult:

    if generation_limiter is not None:
        generation_limiter.acquire()

    try:
        return provider.generate(
            instructions,
            prompt,
            response_schema=response_schema
        )

    except ResponseError as exc:
        raise translate_status(exc.status_code) from exc

    except APIError as exc:
        raise translate_status(exc.code) from exc
    except InteractionStatusError as exc:
        raise translate_status(exc.status_code) from exc

    except InteractionTimeoutError as exc:
        raise LLMError("timeout") from exc

    except InteractionConnectionError as exc:
        raise LLMError("unavailable") from exc

    except InteractionAPIError as exc:
        raise LLMError("provider_error") from exc

    except httpx.TimeoutException as exc:
        raise LLMError("timeout") from exc

    except (ConnectionError, httpx.ConnectError) as exc:
        raise LLMError("unavailable") from exc

    except httpx.RequestError as exc:
        raise LLMError("provider_error") from exc


def generate_with_retry(
    provider: LLMProvider,
    instructions: str,
    prompt: str,
    response_schema: dict | None = None,
    generation_limiter: UsageLimiter | None = None
) -> LLMResult:

    try:
        return generate_once(
            provider, instructions, prompt, response_schema, generation_limiter
        )

    except LLMError as exc:
        if exc.code != "unavailable":
            raise

        logger.warning("Temporary LLM failure. Retrying once.")
        sleep(1)

        return generate_once(
            provider, instructions, prompt, response_schema, generation_limiter
        )
