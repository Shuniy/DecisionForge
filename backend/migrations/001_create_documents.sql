BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY,
    filename TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS document_chunks (
    document_id UUID NOT NULL
        REFERENCES documents(id) ON DELETE CASCADE,

    chunk_index INTEGER NOT NULL,
    page_number INTEGER,
    content TEXT NOT NULL,
    embedding_model TEXT NOT NULL,
    embedding VECTOR(768) NOT NULL,

    PRIMARY KEY (document_id, chunk_index)
);

COMMIT;