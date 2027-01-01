import os

from google import genai
from app.llm.result import LLMResult
from google.genai import types

class GeminiProvider:

    timeout_seconds=int(
        os.getenv("GEMINI_TIMEOUT_SECONDS", "30")
    )

    def __init__(
        self,
        api_key: str,
        model: str,
        free_tier: bool = False,
        timeout_seconds: int = 30
    ):
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=timeout_seconds * 1000,
                retry_options=types.HttpRetryOptions(
                    attempts=1
                )
            )
        )
        self.model = model
        self.free_tier = free_tier

    def generate(
        self,
        instructions: str,
        prompt: str,
        response_schema: dict | None = None
    ) -> str:

        response_format = None

        if response_schema is not None:
            response_format = {
                "type": "text",
                "mime_type": "application/json",
                "schema": response_schema
            }

        response = self.client.interactions.create(
            model=self.model,
            system_instruction=instructions,
            input=prompt,
            response_format=response_format,
            generation_config={
                "max_output_tokens": 1000
            },
            store=False
        )

        usage = response.usage

        return LLMResult(
            text=response.output_text or "",
            provider="gemini",
            model=self.model,
            input_tokens=usage.total_input_tokens if usage else None,
            output_tokens=usage.total_output_tokens if usage else None,
            thinking_tokens=usage.total_thought_tokens if usage else None,
            estimated_api_cost_usd=0.0 if self.free_tier else None
        )