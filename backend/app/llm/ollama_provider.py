from ollama import Client


class OllamaProvider:

    def __init__(self, host: str, model: str):
        self.client = Client(host=host)
        self.model = model

    def generate(
        self,
        instructions: str,
        prompt: str
    ) -> str:

        response = self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": instructions
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            stream=False,
            options={"num_predict": 1000}
        )

        return response.message.content or ""