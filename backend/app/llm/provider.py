from typing import Protocol, Optional


class LLMProvider(Protocol):

    def generate(
        self,
        instructions: str,
        prompt: str,
        response_schema: Optional[dict] = None
    ) -> str:
        ...