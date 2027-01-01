from typing import Protocol
from app.llm.result import LLMResult


class LLMProvider(Protocol):

    def generate(
        self,
        instructions: str,
        prompt: str,
        response_schema: dict | None = None
    ) -> LLMResult:
        ...