from typing import Protocol


class LLMProvider(Protocol):

    def generate(
        self,
        instructions: str,
        prompt: str
    ) -> str:
        ...