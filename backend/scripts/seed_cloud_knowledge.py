from pathlib import Path

from dotenv import dotenv_values

from app.rag.embedding_providers import GeminiEmbeddingProvider
from app.rag.repository import PostgresDocumentRepository
from app.rag.indexing import DocumentIndexingService
from app.usage import UsageLimiter


def main():
    config = dotenv_values(".env.cloud")

    if config.get("GEMINI_FREE_TIER") != "true":
        raise ValueError("Free-tier configuration required.")

    repository = PostgresDocumentRepository(
        config["DATABASE_URL"]
    )

    provider = GeminiEmbeddingProvider(
        api_key=config["GEMINI_API_KEY"],
        limiter=UsageLimiter(
            "embedding_limit",
            "Seed request limit reached.",
            (1, 60)
        )
    )

    path = Path(
        "../docs/knowledge/architecture-guidelines.md"
    )

    for document in repository.list_documents():
        if (
            document.filename == path.name
            and document.embedding_model == provider.model_id
        ):
            print("Document already indexed.")
            return

    content = path.read_bytes()

    if len(content) > 800:
        raise ValueError("Seed document is too large.")

    service = DocumentIndexingService(
        provider=provider,
        repository=repository
    )

    result = service.index_document(
        path.name,
        content
    )

    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()