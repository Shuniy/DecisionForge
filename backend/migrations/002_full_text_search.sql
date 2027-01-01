CREATE INDEX IF NOT EXISTS idx_chunks_fulltext
ON document_chunks
USING GIN (to_tsvector('english', content));