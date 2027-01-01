from google import genai


class GeminiProvider:

    def __init__(self, api_key: str, model: str):
        self.client = genai.Client(api_key=api_key)
        self.model = model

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

        return response.output_text or ""