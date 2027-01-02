from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
from uuid import UUID, uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.rag.embeddings import EmbeddingProvider
from app.rag.embeddings import DIMENSIONS
from app.rag.chunking import chunk_document
from app.rag.ingestion import ingest_document
from app.rag.indexing import DocumentIndexingService
from app.rag.repository import PostgresDocumentRepository
from evaluation.dataset import CORPUS_ROOT, DATASET_PATH, EvaluationDataset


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


def open_corpus_snapshot(
    password: str,
    dataset: EvaluationDataset,
    snapshot: dict,
    model_id: str,
    model_digest: str
) -> tuple[PostgresDocumentRepository, dict[UUID, str]]:
    """Verify and open an existing Step 5.3 corpus without writing to it."""
    config = snapshot["configuration"]
    schema = config["schema"]
    if not re.fullmatch(r"evaluation_[0-9a-f]{32}", schema):
        raise ValueError("Invalid evaluation schema.")

    if (
        config["embedding_model_id"] != model_id
        or config["embedding_model_digest"] != model_digest
        or config["embedding_dimensions"] != DIMENSIONS
    ):
        raise ValueError("Evaluation embedding model differs from the indexed snapshot.")

    if (
        snapshot["dataset_sha256"] != sha256(DATASET_PATH.read_bytes()).hexdigest()
        or [entry["source"] for entry in snapshot["corpus"]] != dataset.corpus
        or (config["chunk_strategy"], config["chunk_size"], config["chunk_overlap"])
        != ("fixed", 800, 100)
    ):
        raise ValueError("Evaluation dataset or chunk configuration differs from the snapshot.")

    source_paths = {}
    expected_rows = set()

    for entry in snapshot["corpus"]:
        source = entry["source"]
        content = (CORPUS_ROOT / source).read_bytes()
        document_id = UUID(entry["document_id"])

        if (
            entry["sha256"] != sha256(content).hexdigest()
            or entry["embedding_model"] != model_id
            or document_id in source_paths
        ):
            raise ValueError("Invalid evaluation corpus entry.")

        source_paths[document_id] = source
        document = ingest_document(Path(source).name, content)
        chunks = chunk_document(document, chunk_size=800, overlap=100)
        if len(chunks) != entry["chunk_count"]:
            raise ValueError("Evaluation chunk count differs from the snapshot.")

        expected_rows.update(
            (
                document_id, document.filename, chunk.chunk_index, chunk.page_number,
                chunk.text, model_id, DIMENSIONS
            )
            for chunk in chunks
        )

    conninfo = make_conninfo(
        evaluation_conninfo(password),
        options=f"-csearch_path={schema},public -cdefault_transaction_read_only=on"
    )

    with psycopg.connect(conninfo) as conn:
        if conn.execute("SELECT current_schema()").fetchone()[0] != schema:
            raise ValueError("Evaluation schema does not exist.")

        rows = conn.execute(
            """
            SELECT d.id, d.filename, c.chunk_index, c.page_number,
                   c.content, c.embedding_model, vector_dims(c.embedding)
            FROM documents d
            LEFT JOIN document_chunks c ON c.document_id = d.id
            """
        ).fetchall()

    if set(rows) != expected_rows:
        raise ValueError("Indexed evaluation rows differ from the corpus manifest.")

    return PostgresDocumentRepository(conninfo), source_paths
