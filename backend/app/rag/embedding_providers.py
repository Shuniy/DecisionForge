import os

from google import genai
from google.genai import types
from ollama import Client

from app.rag.embeddings import (
    DIMENSIONS,
    EmbeddingProvider
)


def format_input(text: str, is_query: bool) -> str:
    if is_query:
        return f"task: search result | query: {text}"

    return f"title: none | text: {text}"


class OllamaEmbeddingProvider:

    model = "embeddinggemma:300m"
    model_id = "ollama:embeddinggemma:300m:768:retrieval-v1"

    def __init__(self, host: str):
        self.client = Client(host=host, timeout=60)

    def embed(
        self,
        texts: list[str],
        *,
        is_query: bool = False
    ) -> list[list[float]]:

        response = self.client.embed(
            model=self.model,
            input=[
                format_input(text, is_query)
                for text in texts
            ],
            truncate=False
        )

        return response.embeddings


class GeminiEmbeddingProvider:

    model = "gemini-embedding-2"
    model_id = "gemini:gemini-embedding-2:768:retrieval-v1"

    def __init__(self, api_key: str):
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=30_000,
                retry_options=types.HttpRetryOptions(
                    attempts=1
                )
            )
        )

    def embed(
        self,
        texts: list[str],
        *,
        is_query: bool = False
    ) -> list[list[float]]:

        contents = [
            types.Content(
                parts=[
                    types.Part(
                        text=format_input(text, is_query)
                    )
                ]
            )
            for text in texts
        ]

        response = self.client.models.embed_content(
            model=self.model,
            contents=contents,
            config=types.EmbedContentConfig(
                output_dimensionality=DIMENSIONS
            )
        )

        return [
            embedding.values or []
            for embedding in response.embeddings or []
        ]


def get_embedding_provider() -> EmbeddingProvider:

    provider = os.getenv("EMBEDDING_PROVIDER", "ollama")

    if provider == "ollama":
        return OllamaEmbeddingProvider(
            host=os.getenv(
                "OLLAMA_HOST",
                "http://localhost:11434"
            )
        )

    if provider == "gemini":
        return GeminiEmbeddingProvider(
            api_key=os.environ["GEMINI_API_KEY"]
        )

    raise ValueError("Unsupported embedding provider.")