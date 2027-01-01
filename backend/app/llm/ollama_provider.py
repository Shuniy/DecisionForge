import logging

from ollama import Client


logger = logging.getLogger(__name__)


class OllamaProvider:

    def __init__(self, host: str, model: str):
        self.client = Client(host=host)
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

        return content or ""
