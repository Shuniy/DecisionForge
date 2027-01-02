from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.rag.embeddings import EmbeddingProvider
from app.rag.indexing import DocumentIndexingService
from app.rag.repository import PostgresDocumentRepository
from evaluation.dataset import CORPUS_ROOT, EvaluationDataset


MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


@dataclass(frozen=True)
class IndexedSource:
    source: str
    document_id: UUID
    sha256: str
    chunk_count: int
    embedding_model: str


def evaluation_conninfo(password: str) -> str:
    if not password:
        raise ValueError("EVALUATION_POSTGRES_PASSWORD is required.")

    return make_conninfo(
        host="127.0.0.1",
        hostaddr="127.0.0.1",
        port=5434,
        dbname="decisionforge_evaluation",
        user="decisionforge_evaluation",
        password=password,
        sslmode="disable",
        options="-csearch_path=public",
        connect_timeout=5
    )


def create_repository(
    password: str
) -> tuple[PostgresDocumentRepository, str, str]:
    """Create a fresh schema in the dedicated local evaluation database."""
    conninfo = evaluation_conninfo(password)
    schema = f"evaluation_{uuid4().hex}"

    with psycopg.connect(conninfo, autocommit=True) as conn:
        version = conn.execute("SHOW server_version").fetchone()[0]
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public")
        conn.execute(
            sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema))
        )

    scoped_conninfo = make_conninfo(
        conninfo, options=f"-csearch_path={schema},public"
    )

    with psycopg.connect(scoped_conninfo, autocommit=True) as conn:
        for migration in sorted(MIGRATIONS.glob("*.sql")):
            conn.execute(migration.read_text(encoding="utf-8"))

    return PostgresDocumentRepository(scoped_conninfo), schema, version


def index_corpus(
    dataset: EvaluationDataset,
    provider: EmbeddingProvider,
    repository: PostgresDocumentRepository,
    corpus_root: Path = CORPUS_ROOT
) -> list[IndexedSource]:
    # The production indexer uses fixed chunks (800 characters, overlap 100).
    service = DocumentIndexingService(provider, repository)
    sources = []

    for source in dataset.corpus:
        content = (corpus_root / source).read_bytes()
        result = service.index_document(Path(source).name, content)
        sources.append(IndexedSource(
            source=source,
            document_id=result.document_id,
            sha256=sha256(content).hexdigest(),
            chunk_count=result.chunk_count,
            embedding_model=result.embedding_model
        ))

    return sources
