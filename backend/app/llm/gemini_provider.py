from google import genai


class GeminiProvider:

    def __init__(self, api_key: str, model: str):
        self.client = genai.Client(api_key=api_key)
        self.model = model

    def generate(
        self,
        instructions: str,
        prompt: str
    ) -> str:

        response = self.client.interactions.create(
            model=self.model,
            system_instruction=instructions,
            input=prompt,
            generation_config={
                "max_output_tokens": 1000
            },
            store=False
        )

        return response.output_text or ""