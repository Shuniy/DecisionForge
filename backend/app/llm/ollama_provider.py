import logging
import os

from ollama import Client
from app.llm.result import LLMResult

logger = logging.getLogger(__name__)


class OllamaProvider:

    timeout_seconds=int(
        os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")
    )

    def __init__(
        self,
        host: str,
        model: str,
        timeout_seconds: int = 120
    ):
        self.client = Client(
            host=host,
            timeout=timeout_seconds
        )
        self.model = model

    def generate(
        self,
        instructions: str,
        prompt: str,
        response_schema: dict | None = None
    ) -> str:

        response = self.client.chat(
            model=self.model,
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": prompt}
            ],
            stream=False,
            think=False,
            format=response_schema,
            options={"num_predict": 1000}
        )

        content = response.message.content
        if not content:
            logger.warning(
                "Ollama returned an empty response (done_reason=%s, tokens=%s)",
                response.done_reason,
                response.eval_count,
            )

        return LLMResult(
            text=response.message.content or "",
            provider="ollama",
            model=self.model,
            input_tokens=response.prompt_eval_count,
            output_tokens=response.eval_count,
            estimated_api_cost_usd=0.0
        )
