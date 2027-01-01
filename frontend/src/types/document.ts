export interface DocumentIndexResponse {
  document_id: string;
  filename: string;
  chunk_count: number;
  embedding_model: string;
}

export interface DocumentSummary extends DocumentIndexResponse {
  created_at: string;
}